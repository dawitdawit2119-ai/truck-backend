from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Query
from fastapi import UploadFile
from fastapi import status
from sqlalchemy.orm import Session

from src.clients import s3
from src.constants import AssignmentStatus
from src.constants import DriverStatus
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.constants import TransporterStatus
from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_transporter
from src.model.business_developer import BusinessDeveloper as BDModel
from src.model.dispatcher_queue import DispatcherQueue
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_activity import ShipmentActivity
from src.model.transporter import Transporter
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipment import TransporterShipment
from src.schemas.transporter import Transporter as TransporterSchema
from src.schemas.transporter import TransporterCreate
from src.services.address_book import add_facilities_to_address_book
from src.services.file_validation import ensure_allowed

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "application/pdf", "image/heic", "image/heif"}
DRIVER_DOCUMENT_CONTENT_TYPES = {"image/jpeg", "image/png", "image/heic", "image/heif", "image/jpg"}
router = APIRouter(prefix="/transporters", tags=["transporters"])


def validate_file_type(file: UploadFile) -> str:
    try:
        return ensure_allowed(file, ALLOWED_CONTENT_TYPES)
    except ValueError as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))


def _get_transporter_shipment(sess: Session, transporter_id: int, shipment_id: UUID) -> Shipment:
    shipment = (
        sess.query(Shipment)
        .filter(Shipment.assigned_transporter_id == transporter_id, Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")
    return shipment


def _get_assigned_driver(sess: Session, shipment: Shipment) -> Driver | None:
    if shipment.assigned_driver_id is None:
        return None
    return sess.query(Driver).filter(Driver.id == shipment.assigned_driver_id).one_or_none()


def _get_transporter_driver(sess: Session, transporter_id: int, driver_id: int) -> Driver:
    driver = sess.query(Driver).filter(Driver.id == driver_id, Driver.transporter_id == transporter_id).one_or_none()
    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")
    return driver


@router.get("/{id}", response_model=TransporterSchema)
def get_by_id(
    id: int, sess: Session = Depends(get_session), auth_user: Transporter = Depends(auth_transporter)
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
    transporter = sess.query(Transporter).filter(Transporter.id == id).first()
    if transporter is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="transporter not found")

    return CustomORJSONResponse(TransporterSchema.model_validate(transporter))


@router.post("/registerTransporter")
def register_transporter(
    transporter_create: TransporterCreate, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    transporter = sess.query(Transporter).filter(Transporter.company_email == transporter_create.company_email).first()
    if transporter:
        raise CustomHTTPException(status_code=status.HTTP_302_FOUND, msg="User exists already")

    verification_code = (
        sess.query(VerificationCode)
        .filter(
            VerificationCode.code == transporter_create.verification_code,
            VerificationCode.email == transporter_create.company_email,
            VerificationCode.user_type == UserType.Transporter,
            VerificationCode.code_type == VerificationCodeType.Register,
            VerificationCode.expires_at >= now_utc(),
        )
        .first()
    )

    if not verification_code:
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid code, please request verification code again"
        )

    transporter_create.account_password = hash_password(transporter_create.account_password)

    bd_id = None
    if transporter_create.referral_code:
        bd = sess.query(BDModel).filter(BDModel.referral_code == transporter_create.referral_code).first()
        if bd:
            bd_id = bd.id

    new_transporter = Transporter(
        **transporter_create.model_dump(exclude_unset=True, exclude={"verification_code", "referral_code"}),
        status_id=TransporterStatus.Registered,
        bd_id=bd_id,
        created_by=1,
        updated_by=1,
    )

    sess.add(new_transporter)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Account Registered")


@router.post("/{id}/upload/businessDocs")
def upload_verification_files(
    id: int,
    id_front: UploadFile = File(...),
    id_back: UploadFile = File(...),
    license_front: UploadFile = File(...),
    license_back: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
    files = {"id_front": id_front, "id_back": id_back, "license_front": license_front, "license_back": license_back}
    client = s3.client()
    now = now_utc()
    for field_key, file in files.items():
        ext = validate_file_type(file)
        key_prefix = f"{auth_user.get_table_name()}/{auth_user.id}/business_docs/{now.isoformat()}/{field_key}"
        client.upload_file(file, key_prefix, ext)

    auth_user.verification_docs_key = now.isoformat()
    auth_user.uploaded_verification_docs = True

    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Business docs uploaded successfully")


@router.post("/{id}/upload/insuranceDocs")
def upload_insurance_docs(
    id: int,
    insurance_doc: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
    client = s3.client()
    now = now_utc()

    try:
        ext = ensure_allowed(insurance_doc, {"application/pdf"})
    except ValueError as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))

    key_prefix = f"{auth_user.get_table_name()}/{auth_user.id}/insurance_docs/{now.isoformat()}/policy"
    client.upload_file(insurance_doc, key_prefix, ext)
    auth_user.status_id = TransporterStatus.Active

    dq = sess.query(DispatcherQueue).filter_by(transporter_id=auth_user.id).one_or_none()
    if not dq:
        sess.add(DispatcherQueue(transporter_id=auth_user.id, created_by=1, updated_by=1))

    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Insurance doc uploaded successfully")


@router.post("/{id}/drivers/{driver_id}/upload/license")
def upload_driver_license_documents(
    id: int,
    driver_id: int,
    license_front: UploadFile = File(...),
    license_back: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    driver = _get_transporter_driver(sess, id, driver_id)

    files = {"license_front": license_front, "license_back": license_back}
    client = s3.client()
    now = now_utc()
    for field_key, file in files.items():
        try:
            ext = ensure_allowed(file, DRIVER_DOCUMENT_CONTENT_TYPES)
        except ValueError as e:
            raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))

        key_prefix = f"{driver.get_table_name()}/{driver.id}/driver_license/{now.isoformat()}/{field_key}"
        client.upload_file(file, key_prefix, ext)
    driver.is_verified = True
    driver.status = DriverStatus.ACTIVE
    driver.updated_at = now
    driver.updated_by = auth_user.id
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Driver license uploaded")


@router.get("/{id}/shipments", response_model=TransporterShipment)
def get_transporter_shipments(
    id: int,
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
    shipping_status: Optional[list[ShippingStatus]] = Query(default=[], alias="shippingStatus"),
    assignment_status: Optional[AssignmentStatus] = Query(default=None, alias="assignmentStatus"),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    query = sess.query(Shipment).filter(Shipment.assigned_transporter_id == id)

    if shipping_status:
        query = query.filter(Shipment.shipping_status.in_(shipping_status))
    if assignment_status:
        query = query.filter(Shipment.assignment_status == assignment_status)

    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())
    raw = page_params.to_raw_params()
    shipments = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [TransporterShipment.model_validate(s) for s in shipments],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shipments retrieved",
    )


@router.get("/{id}/shipments/{shipment_id}", response_model=TransporterShipment)
def get_transporter_shipment_by_id(
    id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = _get_transporter_shipment(sess, id, shipment_id)

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Shipment retrieved"
    )


@router.post("/{id}/shipments/{shipment_id}/pickup", response_model=TransporterShipment)
def mark_pickup_in_progress(
    id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = _get_transporter_shipment(sess, id, shipment_id)
    driver = _get_assigned_driver(sess, shipment)

    if shipment.shipping_status != ShippingStatus.Upcoming:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Shipment must be upcoming to mark as in progress",
        )

    shipment.shipping_status = ShippingStatus.InProgress

    if driver:
        if driver.active_shipment_id and driver.active_shipment_id != shipment.id:
            raise CustomHTTPException(
                status_code=status.HTTP_409_CONFLICT,
                msg="Assigned driver already active on another shipment",
            )
        driver.active_shipment_id = shipment.id

    shipment.activities.append(
        ShipmentActivity(
            shipment_id=shipment.id,
            type=ShipmentActivityType.PickedUp,
            created_by=1,
            updated_by=1,
        )
    )

    sess.flush()

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Pickup started"
    )


@router.post("/{id}/shipments/{shipment_id}/delivery", response_model=TransporterShipment)
def mark_delivery_complete(
    id: int,
    shipment_id: UUID,
    signed_doc: UploadFile | None = File(None),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = _get_transporter_shipment(sess, id, shipment_id)
    driver = _get_assigned_driver(sess, shipment)

    if shipment.returning_container:
        if signed_doc is not None:
            raise CustomHTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                msg="Upload the signed document after the container is returned",
            )
        shipment.is_returning = True
    else:
        if signed_doc is None:
            raise CustomHTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, msg="Signed document required to complete delivery"
            )
        ext = validate_file_type(signed_doc)
        client = s3.client()
        key = f"{shipment.id}/delivery/delivery"
        client.upload_file(signed_doc, key, ext)
        shipment.shipping_status = ShippingStatus.Past
        shipment.is_returning = False
        if driver:
            driver.active_shipment_id = None
        add_facilities_to_address_book(sess, shipment)

    shipment.activities.append(
        ShipmentActivity(
            shipment_id=shipment.id,
            type=ShipmentActivityType.DeliveryCompleted,
            created_by=1,
            updated_by=1,
        )
    )

    sess.flush()

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Delivery completed"
    )


@router.post("/{id}/shipments/{shipment_id}/containerReturn", response_model=TransporterShipment)
def container_return(
    id: int,
    shipment_id: UUID,
    signed_doc: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if auth_user.id != id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = _get_transporter_shipment(sess, id, shipment_id)
    driver = _get_assigned_driver(sess, shipment)

    if not shipment.returning_container:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment not returning container")

    ext = validate_file_type(signed_doc)
    client = s3.client()
    key = f"{shipment.id}/delivery/delivery"
    client.upload_file(signed_doc, key, ext)

    shipment.shipping_status = ShippingStatus.Past
    shipment.is_returning = False

    if driver:
        driver.active_shipment_id = None

    add_facilities_to_address_book(sess, shipment)

    shipment.activities.append(
        ShipmentActivity(
            shipment_id=shipment.id,
            type=ShipmentActivityType.ContainerReturned,
            created_by=1,
            updated_by=1,
        )
    )

    sess.flush()

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Container returned"
    )
