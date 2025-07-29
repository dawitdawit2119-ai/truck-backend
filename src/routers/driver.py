from __future__ import annotations

from typing import Optional
from typing import Union
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Query
from fastapi import UploadFile
from fastapi import status
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy import or_
from sqlalchemy.orm import Session

from src.clients import s3
from src.constants import DriverStatus
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.core.config import CONFIG
from src.core.config import Env
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.email_utils import send_email
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_driver
from src.middlewares.auth_user import auth_transporter
from src.middlewares.auth_user import auth_user
from src.model.address_book_entry import AddressBookEntry
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_activity import ShipmentActivity
from src.model.transporter import Transporter
from src.routers.auth import hash_password
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.driver import Driver as DriverSchema
from src.schemas.driver import DriverCreate
from src.schemas.driver import DriverUpdate
from src.schemas.shipment import DriverShipment
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import TransporterShipment

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/heic", "image/heif"}

router = APIRouter(prefix="/drivers", tags=["drivers"])


def generate_driver_register_link(driver_id: int) -> str:
    serializer = URLSafeTimedSerializer(CONFIG.TOKEN_SECRET)
    token = serializer.dumps(dict(driver_id=driver_id), salt="driver-registration")

    return (
        f"https://{CONFIG.ENV.value}-driver.wetruck.ai/pages/register?token={token}"
        if CONFIG.ENV != Env.PROD
        else f"https://driver.wetruck.ai/register?token={token}"
    )


def send_driver_register_email(driver_id: int, email: str) -> None:
    link = generate_driver_register_link(driver_id)
    send_email(email, "Driver Registration", f"Please click on the link to register: {link}")


def verify_driver_register_token(token: str) -> int:
    serializer = URLSafeTimedSerializer(CONFIG.TOKEN_SECRET)
    try:
        data = serializer.loads(token, salt="driver-registration")
    except Exception:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    return int(data.get("driver_id"))


def _add_address(sess: Session, facility: FacilityDetails, shipper_id: UUID) -> None:
    existing = (
        sess.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == shipper_id,
            AddressBookEntry.address == facility.address,
            AddressBookEntry.region == facility.region,
            AddressBookEntry.country == facility.country,
            AddressBookEntry.is_deleted.isnot(True),
        )
        .one_or_none()
    )
    if not existing:
        entry = AddressBookEntry(
            shipper_id=shipper_id,
            name=facility.name or facility.address,
            contact_name=facility.contact_name or "",
            contact_phone_number=facility.contact_phone_number or "",
            contact_email=facility.contact_email or "",
            notes=facility.notes,
            country=facility.country,
            region=facility.region,
            address=facility.address,
            is_deleted=False,
            created_by=1,
            updated_by=1,
        )
        sess.add(entry)


def _add_facilities_to_address_book(sess: Session, shipment: Shipment) -> None:
    _add_address(sess, shipment.pickup_facility, shipment.shipper_id)
    _add_address(sess, shipment.delivery_facility, shipment.shipper_id)


@router.get("/registerDriver", response_model=DriverSchema)
def get_driver_for_register(token: str, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    driver_id = verify_driver_register_token(token)
    driver = sess.query(Driver).filter_by(id=driver_id).first()

    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")

    return CustomORJSONResponse(
        DriverSchema.model_validate(driver),
        code=status.HTTP_200_OK,
        msg="Driver retrieved",
    )


@router.post("/registerDriver", response_model=DriverSchema)
def complete_driver_register(
    driver_update: DriverUpdate,
    token: str = Query(...),
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:
    driver_id = verify_driver_register_token(token)
    driver = sess.query(Driver).filter_by(id=driver_id).first()
    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")

    if driver.status == DriverStatus.ACTIVE:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Driver already active")

    for field, value in driver_update.model_dump(exclude_unset=True, exclude={"account_password"}).items():
        setattr(driver, field, value)

    driver.account_password = hash_password(driver_update.account_password)
    driver.status = DriverStatus.ACTIVE

    sess.flush()

    return CustomORJSONResponse(
        DriverSchema.model_validate(driver),
        code=status.HTTP_200_OK,
        msg="Driver signed up successfully",
    )


@router.get("", response_model=DriverSchema)
def get_drivers(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
    driver_status: Optional[DriverStatus] = Query(default=None, alias="driverStatus"),
) -> CustomORJSONResponse:
    query = sess.query(Driver).filter(Driver.transporter_id == auth_user.id)

    if driver_status:
        query = query.filter(Driver.status == driver_status)

    query = query.order_by(Driver.updated_at.asc() if sort_params.sort_order == "asc" else Driver.updated_at.desc())
    raw_params = page_params.to_raw_params()
    query = query.offset(raw_params.offset).limit(raw_params.limit)

    drivers = query.all()

    return CustomORJSONResponse(
        [DriverSchema.model_validate(driver) for driver in drivers],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Drivers retrieved",
    )


@router.get("/search")
def search_drivers(
    q: str = Query(..., description="Search drivers by name, email, phone or license"),
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    query = sess.query(Driver).filter(Driver.transporter_id == auth_user.id)
    query = query.filter(
        or_(
            Driver.first_name.ilike(f"%{q}%"),
            Driver.last_name.ilike(f"%{q}%"),
            Driver.phone_number.ilike(f"%{q}%"),
            Driver.email.ilike(f"%{q}%"),
            Driver.driver_license_number.ilike(f"%{q}%"),
        )
    )

    query = query.order_by(Driver.updated_at.asc() if sort_params.sort_order == "asc" else Driver.updated_at.desc())
    raw = page_params.to_raw_params()
    drivers = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [DriverSchema.model_validate(driver) for driver in drivers],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Drivers retrieved based on search",
    )


@router.get("/{driver_id}", response_model=DriverSchema)
def get_driver_by_id(
    driver_id: int,
    sess: Session = Depends(get_session),
    auth_user: Union[Transporter, Driver] = Depends(auth_user),
) -> CustomORJSONResponse:
    if isinstance(auth_user, Transporter):
        driver = sess.query(Driver).filter_by(id=driver_id, transporter_id=auth_user.id).first()
    elif isinstance(auth_user, Driver):
        if auth_user.id != driver_id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
        driver = sess.query(Driver).filter_by(id=driver_id).first()

    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")

    return CustomORJSONResponse(DriverSchema.model_validate(driver), code=status.HTTP_200_OK, msg="Driver retrieved")


@router.post("/", response_model=DriverSchema)
def add_driver(
    driver_create: DriverCreate,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if driver_create.transporter_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    existing_driver = (
        sess.query(Driver).filter_by(email=driver_create.email, transporter_id=driver_create.transporter_id).first()
    )

    if existing_driver:
        if existing_driver.status in (DriverStatus.ACTIVE, DriverStatus.INACTIVE):
            raise CustomHTTPException(
                status_code=status.HTTP_409_CONFLICT, msg="Driver with this email already signed up"
            )

        else:
            send_driver_register_email(existing_driver.id, existing_driver.email)
            existing_driver.status = DriverStatus.INVITED

            return CustomORJSONResponse(DriverSchema.model_validate(existing_driver))

    new_driver = Driver(
        first_name=driver_create.first_name,
        last_name=driver_create.last_name,
        phone_number=driver_create.phone_number,
        email=driver_create.email,
        driver_license_number=driver_create.driver_license_number,
        transporter_id=driver_create.transporter_id,
        status=DriverStatus.REGISTERED,
        created_by=1,
        updated_by=1,
    )
    sess.add(new_driver)
    sess.flush()

    send_driver_register_email(new_driver.id, new_driver.email)
    new_driver.status = DriverStatus.INVITED

    return CustomORJSONResponse(DriverSchema.model_validate(new_driver))


@router.patch("/{driver_id}/deactivate", response_model=DriverSchema)
def deactivate_driver(
    driver_id: int,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    driver = sess.query(Driver).filter_by(id=driver_id, transporter_id=auth_user.id).first()
    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")

    if not driver.is_verified:
        raise CustomHTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, msg="Driver not verified")

    driver.status = DriverStatus.INACTIVE
    sess.flush()

    return CustomORJSONResponse(DriverSchema.model_validate(driver), msg="Driver deactivated")


@router.patch("/{driver_id}/activate", response_model=DriverSchema)
def activate_driver(
    driver_id: int,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    driver = sess.query(Driver).filter_by(id=driver_id, transporter_id=auth_user.id).first()
    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Driver not found")

    if not driver.is_verified:
        raise CustomHTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, msg="Driver not verified")

    driver.status = DriverStatus.ACTIVE
    sess.flush()

    return CustomORJSONResponse(DriverSchema.model_validate(driver), msg="Driver activated")


@router.post("/{driver_id}/upload/license")
def upload_driver_license(
    driver_id: int,
    license_front: UploadFile = File(...),
    license_back: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    if auth_user.id != driver_id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    files = {"license_front": license_front, "license_back": license_back}
    client = s3.client()
    now = now_utc()
    for key, file in files.items():
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise CustomHTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, msg=f"Unsupported file type: {file.content_type}"
            )

        key_prefix = f"{auth_user.get_table_name()}/{auth_user.id}/driver_license/{now.isoformat()}/{key}"
        client.upload_file(file, key_prefix)

    auth_user.is_verified = True
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Driver license uploaded")


@router.get("/{driver_id}/shipments", response_model=TransporterShipment)
def get_driver_shipments(
    driver_id: int,
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Union[Transporter, Driver] = Depends(auth_user),
    shipping_status: Optional[list[ShippingStatus]] = Query(default=[], alias="shippingStatus"),
) -> CustomORJSONResponse:
    if isinstance(auth_user, Transporter):
        query = sess.query(Shipment).filter(
            Shipment.assigned_transporter_id == auth_user.id, Shipment.assigned_driver_id == driver_id
        )

    elif isinstance(auth_user, Driver):
        if auth_user.id != driver_id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

        query = sess.query(Shipment).filter(Shipment.assigned_driver_id == driver_id)

    if shipping_status:
        query = query.filter(Shipment.shipping_status.in_(shipping_status))

    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())
    raw = page_params.to_raw_params()
    shipments = query.offset(raw.offset).limit(raw.limit).all()

    shipments_schema: list[Union[DriverShipment, TransporterShipment]] = []
    if isinstance(auth_user, Transporter):
        shipments_schema = [TransporterShipment.model_validate(s) for s in shipments]
    elif isinstance(auth_user, Driver):
        shipments_schema = [DriverShipment.model_validate(s) for s in shipments]

    return CustomORJSONResponse(
        shipments_schema,
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shipments retrieved",
    )


@router.get("/{driver_id}/shipments/{shipment_id}", response_model=TransporterShipment)
def get_driver_shipment_by_id(
    driver_id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Union[Driver, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:
    if isinstance(auth_user, Driver):
        if auth_user.id != driver_id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")
        shipment = (
            sess.query(Shipment)
            .filter(Shipment.assigned_driver_id == driver_id, Shipment.id == shipment_id)
            .one_or_none()
        )
    elif isinstance(auth_user, Transporter):
        shipment = (
            sess.query(Shipment)
            .filter(
                Shipment.assigned_transporter_id == auth_user.id,
                Shipment.assigned_driver_id == driver_id,
                Shipment.id == shipment_id,
            )
            .one_or_none()
        )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")
    shipment_schema = (
        TransporterShipment.model_validate(shipment)
        if isinstance(auth_user, Transporter)
        else DriverShipment.model_validate(shipment)
    )
    return CustomORJSONResponse(shipment_schema, code=status.HTTP_200_OK, msg="Shipment retrieved")


@router.post("/{driver_id}/shipments/{shipment_id}/inTransitToPickup", response_model=TransporterShipment)
def mark_in_transit_to_pickup(
    driver_id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    if auth_user.id != driver_id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = (
        sess.query(Shipment).filter(Shipment.id == shipment_id, Shipment.assigned_driver_id == driver_id).one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    shipment.shipping_status = ShippingStatus.InProgress
    if auth_user.active_shipment_id:
        raise CustomHTTPException(
            status_code=status.HTTP_409_CONFLICT, msg="Not allow to start work on multiple shipments at the same time"
        )

    auth_user.active_shipment_id = shipment.id
    shipment.activities.append(
        ShipmentActivity(
            shipment_id=shipment.id,
            type=ShipmentActivityType.InTransitToPickup,
            created_by=1,
            updated_by=1,
        )
    )
    sess.flush()

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Driver In Transit To Pickup"
    )


@router.post("/{driver_id}/shipments/{shipment_id}/delivery", response_model=TransporterShipment)
def mark_delivery_complete(
    driver_id: int,
    shipment_id: UUID,
    signed_doc: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    if auth_user.id != driver_id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    if signed_doc.content_type not in ALLOWED_CONTENT_TYPES:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, msg=f"Unsupported file type: {signed_doc.content_type}"
        )

    shipment = (
        sess.query(Shipment).filter(Shipment.id == shipment_id, Shipment.assigned_driver_id == driver_id).one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    file_name = "".join(signed_doc.filename.split(".")[:-1]) if signed_doc.filename else "delivery"
    key = f"{shipment.id}/delivery/{file_name}"
    client = s3.client()
    client.upload_file(signed_doc, key)

    if shipment.returning_container:
        shipment.is_returning = True
    else:
        shipment.shipping_status = ShippingStatus.Past
        shipment.is_returning = False
        auth_user.active_shipment_id = None
        _add_facilities_to_address_book(sess, shipment)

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


@router.post("/{driver_id}/shipments/{shipment_id}/containerReturn", response_model=TransporterShipment)
def container_return(
    driver_id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    if auth_user.id != driver_id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    shipment = (
        sess.query(Shipment).filter(Shipment.id == shipment_id, Shipment.assigned_driver_id == driver_id).one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if not shipment.returning_container:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment not returning container")

    shipment.shipping_status = ShippingStatus.Past
    shipment.is_returning = False
    auth_user.active_shipment_id = None
    _add_facilities_to_address_book(sess, shipment)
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
