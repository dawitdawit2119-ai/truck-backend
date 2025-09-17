from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import UploadFile
from fastapi import status
from sqlalchemy import update
from sqlalchemy.orm import Session

from src.clients import s3
from src.constants import VerificationCodeType
from src.core.app_logging import logger
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_shipper
from src.model.shipper import Shipper
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password
from src.routers.responses import CustomORJSONResponse
from src.schemas.shipper import Shipper as ShipperSchema
from src.schemas.shipper import ShipperCreate
from src.schemas.shipper import ShipperUpdate
from src.schemas.shipper import VerificationFileUrl
from src.services.file_validation import ensure_allowed

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "application/pdf", "image/heic", "image/heif"}
router = APIRouter(
    prefix="/shippers",
    tags=["shippers"],
)


def validate_file_type(file: UploadFile) -> str:
    try:
        return ensure_allowed(file, ALLOWED_CONTENT_TYPES)
    except ValueError as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))


@router.get("/{id}")
def get_by_id(
    id: UUID, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_shipper)
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
    shipper = sess.query(Shipper).filter(Shipper.id == id).first()
    if shipper is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipper not found")

    return CustomORJSONResponse(ShipperSchema.model_validate(shipper))


# @router.get("")
# def get_shippers(
#     page_params: PageParams = Depends(),
#     sort_params: SortParams = Depends(),
#     sess: Session = Depends(get_session),
#     auth_user: Shipper = Depends(auth_user),
# ) -> CustomORJSONResponse:
#     # TODO: add check access for user type/role
#     query = sess.query(Shipper)
#     query = (
#         query.order_by(asc(Shipper.updated_at) if sort_params.sort_order == "asc" else desc(Shipper.updated_at))
#         .offset(page_params.to_raw_params().offset)
#         .limit(page_params.to_raw_params().limit)
#     )

#     shippers = query.all()
#     shippers_schema = [ShipperSchema.model_validate(shipper) for shipper in shippers]

#     return CustomORJSONResponse(
#         shippers_schema,
#         page_params=page_params,
#         code=status.HTTP_200_OK,
#         msg="Shippers retrieved",
#     )


@router.put("/{id}")
def update_shipper(
    id: UUID,
    shipper_update: ShipperUpdate,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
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
        **shipper_create.model_dump(exclude_unset=True, exclude={"verification_code"}),
        is_active=True,
        created_by=1,
        updated_by=1,
    )

    sess.add(new_shipper)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Account Registered")


@router.post("/{id}/upload/verificationDocs")
def upload_verification_files(
    id: UUID,
    id_front: UploadFile = File(...),
    id_back: UploadFile = File(...),
    business_license: UploadFile = File(...),
    custom_agent_id_front: UploadFile = File(...),
    custom_agent_id_back: UploadFile = File(...),
    custom_business_certificate: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
    files = {
        "id_front": id_front,
        "id_back": id_back,
        "business_license": business_license,
        "custom_agent_id_front": custom_agent_id_front,
        "custom_agent_id_back": custom_agent_id_back,
        "custom_business_certificate": custom_business_certificate,
    }
    client = s3.client()
    now = now_utc()
    try:
        for field_key, file in files.items():
            ext = validate_file_type(file)
            key_prefix = f"{auth_user.get_table_name()}/{auth_user.id}/{now.isoformat()}/{field_key}"
            client.upload_file(file, key_prefix, ext)

        auth_user.verification_docs_key = now.isoformat()
        auth_user.uploaded_verification_docs = True
        sess.flush()
    except Exception:
        logger.exception("Verification docs upload failed", extra=dict(shipper_id=str(id)))
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Upload failed")

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Documents uploaded successfully")


@router.get("/{id}/review/verificationDocs")
def get_verification_docs(id: UUID, auth_user: Shipper = Depends(auth_shipper)) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    client = s3.client()
    response = client.find_object_keys(f"{auth_user.get_table_name()}/{auth_user.id}/{auth_user.verification_docs_key}")
    urls = {}
    try:
        for obj in response.get("Contents", []):
            file_key = obj["Key"]
            doc_type = file_key.split("/")[-1].split(".")[0]
            presigned_url = client.get_presigned_url_read(file_key)
            urls[doc_type] = presigned_url
    except Exception:
        logger.exception("Shipper verification docs retrieve failed", extra=dict(shipper_id=str(id)))
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Retrieve failed")

    return CustomORJSONResponse(VerificationFileUrl(**urls), code=status.HTTP_200_OK, msg="Verification Docs Retrieved")
