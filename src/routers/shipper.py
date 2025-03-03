from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status

# from fastapi.responses import RedirectResponse
from sqlalchemy import asc
from sqlalchemy import desc
from sqlalchemy import update
from sqlalchemy.orm import Session

from src.constants import VerificationCodeType
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_user
from src.model.shipper import Shipper
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipper import Shipper as ShipperSchema
from src.schemas.shipper import ShipperCreate
from src.schemas.shipper import ShipperUpdate

router = APIRouter(
    prefix="/shippers",
    tags=["shippers"],
)


@router.get("/{id}")
def get_by_id(
    id: UUID, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_user)
) -> CustomORJSONResponse:
    shipper = sess.query(Shipper).filter(Shipper.id == id).first()
    if shipper is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipper not found")
    if auth_user.id != shipper.id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    return CustomORJSONResponse(ShipperSchema.model_validate(shipper))


@router.get("")
def get_shippers(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    # TODO: add check access for user type/role
    query = sess.query(Shipper)
    query = (
        query.order_by(asc(Shipper.updated_at) if sort_params.sort_order == "asc" else desc(Shipper.updated_at))
        .offset(page_params.to_raw_params().offset)
        .limit(page_params.to_raw_params().limit)
    )

    shippers = query.all()
    shippers_schema = [ShipperSchema.model_validate(shipper) for shipper in shippers]

    return CustomORJSONResponse(
        shippers_schema,
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shippers retrieved",
    )


@router.put("/{id}")
def update_shipper(
    id: UUID,
    shipper_update: ShipperUpdate,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    shipper = sess.query(Shipper).filter(Shipper.id == id).first()

    if shipper is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if auth_user.id != shipper.id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    if shipper.email != shipper_update.email:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Email update not allowed")

    stmt = (
        update(Shipper)
        .where(Shipper.id == id)
        .values(dict(**shipper_update.model_dump(exclude_unset=True, exclude={"email"})))
    )

    sess.execute(stmt)

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Shipper updated")
    # return RedirectResponse(f"/api/v1/shippers/{id}", status_code=303)
    # return success


@router.post("/registerShipper")
def register_shipper(shipper_create: ShipperCreate, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    shipper = sess.query(Shipper).filter(Shipper.email == shipper_create.email).first()
    if shipper:
        raise CustomHTTPException(status_code=status.HTTP_302_FOUND, msg="User exists already")

    verification_code = (
        sess.query(VerificationCode)
        .filter(
            VerificationCode.code == shipper_create.verification_code,
            VerificationCode.email == shipper_create.email,
            VerificationCode.code_type == VerificationCodeType.Register,
            VerificationCode.expires_at >= now_utc(),
        )
        .first()
    )

    if not verification_code:
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid code, please request verification code again"
        )

    shipper_create.account_password = hash_password(shipper_create.account_password)

    new_shipper = Shipper(
        **shipper_create.model_dump(exclude_unset=True, exclude={"verification_code"}), created_by=1, updated_by=1
    )

    sess.add(new_shipper)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Account Registered")
