from __future__ import annotations

import secrets
import string

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from sqlalchemy.orm import Session

from src.constants import VerificationCodeType
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException
from src.model.business_developer import BusinessDeveloper as BDModel
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password
from src.routers.responses import CustomORJSONResponse
from src.schemas.bussiness_developer import BD as BDSchema
from src.schemas.bussiness_developer import BDCreate

router = APIRouter(prefix="/bds", tags=["bds"])


def _generate_referral_code(sess: Session, length: int = 8) -> str:
    while True:
        alphabet = string.ascii_uppercase + string.digits
        code = "".join(secrets.choice(alphabet) for _ in range(length))
        exists = sess.query(BDModel).filter(BDModel.referral_code == code).first()
        if not exists:
            return code


@router.post("/register")
def register_bd(bd_create: BDCreate, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    existing = sess.query(BDModel).filter(BDModel.email == bd_create.email).first()
    if existing:
        raise CustomHTTPException(status_code=status.HTTP_302_FOUND, msg="User exists already")

    verification_code = (
        sess.query(VerificationCode)
        .filter(
            VerificationCode.code == bd_create.verification_code,
            VerificationCode.email == bd_create.email,
            VerificationCode.code_type == VerificationCodeType.Register,
            VerificationCode.expires_at >= now_utc(),
        )
        .first()
    )

    if not verification_code:
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid code, please request verification code again"
        )

    bd_create.account_password = hash_password(bd_create.account_password)
    referral_code = _generate_referral_code(sess)
    new_bd = BDModel(
        **bd_create.model_dump(exclude_unset=True, exclude={"verification_code"}),
        referral_code=referral_code,
        created_by=1,
        updated_by=1,
    )
    sess.add(new_bd)
    sess.flush()
    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Account Registered")


@router.get("/{id}", response_model=BDSchema)
def get_bd(id: int, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    bd = sess.query(BDModel).filter(BDModel.id == id).first()
    if not bd:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="BD not found")
    return CustomORJSONResponse(BDSchema.model_validate(bd))
