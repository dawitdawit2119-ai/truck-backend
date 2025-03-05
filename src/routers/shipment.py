import random
import string
from typing import Optional
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy.orm import Session

from src.constants import ShippingStatus
from src.core.db import get_session
from src.core.dt import now_utc_date
from src.core.exceptions import CustomHTTPException
from src.core.str import convert_pascal_to_snake
from src.middlewares.auth_user import auth_user
from src.model.address_book_entry import AddressBookEntry
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipment import Shipment as ShipmentSchema
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentBaseRate
from src.schemas.shipment import ShipmentCount
from src.schemas.shipment import ShipmentCreate
from src.schemas.shipment import ShipmentDetails
from src.schemas.shipment import ShipmentFacilityUpdate

router = APIRouter(
    prefix="/shipments",
    tags=["shipments"],
)


BASE_RATE = 70000
DURATION = 2


def generate_random_reference_number() -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def generate_reference_number() -> str:
    prefix = "WT"
    today = now_utc_date().isoformat()
    return "-".join([prefix, today, generate_random_reference_number()])


def get_base_rate() -> float:
    return BASE_RATE


def get_duration() -> int:
    return DURATION


def add_new_address(sess: Session, address: str, auth_user: Shipper) -> None:
    existing_address = (
        sess.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == auth_user.id,
            AddressBookEntry.address == address,
        )
        .one_or_none()
    )
    if not existing_address:
        new_address = AddressBookEntry(shipper_id=auth_user.id, address=address, created_by=1, updated_by=1)
        sess.add(new_address)


def is_address_in_same_city(city: str, address: str) -> None:
    if city not in address:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="city not matched with facility address ")


@router.get("/counts")
def get_shipment_counts(
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    query = sess.query(Shipment).filter(Shipment.shipper_id == auth_user.id)
    total = query.count()

    status_counts = {
        convert_pascal_to_snake(shipping_status.name): query.filter(Shipment.shipping_status == shipping_status).count()
        for shipping_status in ShippingStatus
    }
    shipment_counts = ShipmentCount(total=total, **status_counts)
    return CustomORJSONResponse(
        shipment_counts,
        code=status.HTTP_200_OK,
        msg="Shipment Counts Returned",
    )


@router.get("")
def get_shipments(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
    shipping_status: Optional[ShippingStatus] = Query(ShippingStatus.Upcoming, alias="shippingStatus"),
) -> CustomORJSONResponse:
    query = sess.query(Shipment).filter(Shipment.shipper_id == auth_user.id)
    if shipping_status:
        query = query.filter(Shipment.shipping_status == shipping_status)

    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())

    raw_params = page_params.to_raw_params()
    query = query.offset(raw_params.offset).limit(raw_params.limit)

    shipments = query.all()

    return CustomORJSONResponse(
        [ShipmentSchema.model_validate(s) for s in shipments],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shipments retrieved",
    )


@router.get("/search")
def search_shipments(
    q: str = Query(..., description="Search shipments by reference number, and etc.."),
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    query = sess.query(Shipment).filter(Shipment.shipper_id == auth_user.id, Shipment.reference_number.ilike(f"%{q}%"))
    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())
    raw_params = page_params.to_raw_params()
    query = query.offset(raw_params.offset).limit(raw_params.limit)
    shipments = query.all()

    return CustomORJSONResponse(
        [ShipmentSchema.model_validate(s) for s in shipments],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shipments retrieved based on reference number search",
    )


@router.get("/{shipment_id}", response_model=ShipmentSchema)
def get_shipment(
    shipment_id: UUID, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_user)
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment).filter(Shipment.id == shipment_id, Shipment.shipper_id == auth_user.id).one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment), code=status.HTTP_200_OK, msg="Shipment retrieved"
    )


@router.post("/calculateBaseRate")
def calculate_base_rate(shipment_base: ShipmentBase, auth_user: Shipper = Depends(auth_user)) -> CustomORJSONResponse:
    base_rate = get_base_rate()
    duration = get_duration()
    return CustomORJSONResponse(
        ShipmentBaseRate(**shipment_base.model_dump(), base_rate=base_rate, duration=duration),
        code=status.HTTP_200_OK,
        msg="Base Rate and Duration Calculated",
    )


@router.post("")
def create_shipment(
    shipment_create: ShipmentCreate, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_user)
) -> CustomORJSONResponse:
    reference_number = generate_reference_number()
    shipment = Shipment(
        **shipment_create.model_dump(exclude_unset=True, exclude_none=True),
        reference_number=reference_number,
        shipping_status=ShippingStatus.NeedsAttention,
        created_by=1,
        updated_by=1,
    )

    if shipment_create.pickup_facility is not None:
        is_address_in_same_city(shipment.pickup_city, shipment_create.pickup_facility.address)
        shipment.pickup_facility = shipment_create.pickup_facility
        add_new_address(sess, shipment_create.pickup_facility.address, auth_user)

    if shipment_create.delivery_facility is not None:
        is_address_in_same_city(shipment.delivery_city, shipment_create.delivery_facility.address)
        shipment.delivery_facility = shipment_create.delivery_facility
        add_new_address(sess, shipment_create.delivery_facility.address, auth_user)

    sess.add(shipment)
    sess.flush()

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="New Shipment Created",
    )


@router.put("/{shipment_id}/facilities", response_model=ShipmentSchema)
def update_shipment_facilities(
    shipment_id: UUID,
    facility_update: ShipmentFacilityUpdate,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to update this shipment")

    if facility_update.pickup_facility is not None:
        if shipment.is_finalized:
            raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment already finalized")
        is_address_in_same_city(shipment.pickup_city, facility_update.pickup_facility.address)
        shipment.pickup_facility = facility_update.pickup_facility
        add_new_address(sess, facility_update.pickup_facility.address, auth_user)

    if facility_update.delivery_facility is not None:
        if shipment.is_finalized:
            raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment already finalized")
        is_address_in_same_city(shipment.delivery_city, facility_update.delivery_facility.address)
        shipment.delivery_facility = facility_update.delivery_facility
        add_new_address(sess, facility_update.delivery_facility.address, auth_user)

    sess.commit()
    shipment_resp = ShipmentSchema.model_validate(shipment)
    return CustomORJSONResponse(
        shipment_resp,
        code=status.HTTP_200_OK,
        msg="Shipment facilities updated",
    )


@router.put("/{shipment_id}/finalize")
def finalize_shipment(
    shipment_id: UUID,
    shipment_details: ShipmentDetails,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to update this shipment")

    if shipment.is_finalized:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment details are finalized and cannot be updated"
        )

    shipment.shipment_details = shipment_details
    shipment.is_finalized = True
    shipment.shipping_status = ShippingStatus.Upcoming
    sess.commit()

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="Shipment finalized and details updated",
    )
