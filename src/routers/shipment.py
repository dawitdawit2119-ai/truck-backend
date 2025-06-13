from __future__ import annotations

import math
import random
import string
from datetime import timedelta
from typing import Optional
from typing import Union
from uuid import UUID

from botocore.exceptions import NoCredentialsError
from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Query
from fastapi import UploadFile
from fastapi import status
from pydantic import EmailStr
from sqlalchemy import nullsfirst
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.clients import google_maps
from src.clients import s3
from src.constants import AssignmentStatus
from src.constants import DriverStatus
from src.constants import LoadPriority
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.constants import TruckStatus
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.dt import now_utc_date
from src.core.email_utils import send_email
from src.core.exceptions import CustomHTTPException
from src.core.str import convert_pascal_to_snake
from src.jobs.queue import enqueue_job
from src.middlewares.auth_user import auth_shipper
from src.middlewares.auth_user import auth_user
from src.model.address_book_entry import AddressBookEntry
from src.model.dispatcher_queue import DispatcherQueue
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_activity import ShipmentActivity
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import LatLng
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipment import Assignment
from src.schemas.shipment import BolDoc
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import RouteInfo
from src.schemas.shipment import Shipment as ShipmentSchema
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentBaseRate
from src.schemas.shipment import ShipmentCount
from src.schemas.shipment import ShipmentCreate
from src.schemas.shipment import ShipmentDetails
from src.schemas.shipment import ShipmentFacilityUpdate
from src.schemas.shipment import ShipmentRating
from src.schemas.shipment import TransporterShipment

ALLOWED_CONTENT_TYPES = {"application/pdf"}

router = APIRouter(
    prefix="/shipments",
    tags=["shipments"],
)


def validate_file_type(file: UploadFile) -> None:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, msg=f"Unsupported file type: {file.content_type}"
        )


UNIT_RATE = 350000

DORALEH_COORDS = LatLng(latitude=11.590, longitude=43.095)
MODJO_COORDS = LatLng(latitude=8.6500, longitude=39.0830)
KALITY_COORDS = LatLng(latitude=8.895831, longitude=38.789162)
ADAMA_COORDS = LatLng(latitude=8.514477, longitude=39.269257)
EASTERN_COORDS = LatLng(latitude=8.8087171, longitude=38.9146087)
BOLE_LEMI_COORDS = LatLng(latitude=8.971450, longitude=38.856808)

DJIBOUTI_PORTS = [DORALEH_COORDS]
ETHIOPA_PORTS = [ADAMA_COORDS, MODJO_COORDS, EASTERN_COORDS, KALITY_COORDS, BOLE_LEMI_COORDS]


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance between two points
    on the Earth specified by (lat1, lon1) and (lat2, lon2).

    Returns:
        Distance in kilometers.
    """
    # Radius of Earth in kilometers. Use 6371 for km, 3958.8 for miles.
    R = 6371.0

    # Convert degrees to radians
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    # Haversine formula
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    # Distance = R * c
    return R * c


def generate_random_reference_number() -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def generate_reference_number() -> str:
    prefix = "WT"
    today = now_utc_date().isoformat()
    return "-".join([prefix, today, generate_random_reference_number()])


def get_initial_base_rate(shipment_base: ShipmentBase) -> Optional[int]:
    base_rate = UNIT_RATE
    match shipment_base.load_priority:
        case LoadPriority.Low:
            priority_fee = -30000
        case LoadPriority.High:
            priority_fee = 50000
        case _:
            priority_fee = 0
    if shipment_base.returning_container:
        base_rate += 10000
    return base_rate + priority_fee


def in_range(origin_coords: LatLng, destination_coords: LatLng, limit: float = 10.0) -> bool:
    return (
        haversine_distance(
            origin_coords.latitude, origin_coords.longitude, destination_coords.latitude, destination_coords.longitude
        )
        < limit
    )


def calculate_route(pickup_facility: FacilityDetails, delivery_facility: FacilityDetails) -> Optional[RouteInfo]:
    client = google_maps.client()
    pickup = [pickup_facility.address, pickup_facility.region, pickup_facility.country]
    delivery = [delivery_facility.address, delivery_facility.region, delivery_facility.country]
    origin = ", ".join([i for i in pickup if i])
    destination = ", ".join([i for i in delivery if i])

    route_info = client.get_route_distance_time(origin, destination)

    return route_info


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
    auth_user: Shipper = Depends(auth_shipper),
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
    auth_user: Shipper = Depends(auth_shipper),
    shipping_status: Optional[ShippingStatus] = Query(default=None, alias="shippingStatus"),
) -> CustomORJSONResponse:
    query = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.shipper_id == auth_user.id)
    )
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
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    query = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.shipper_id == auth_user.id, Shipment.reference_number.ilike(f"%{q}%"))
    )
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
    shipment_id: UUID, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_shipper)
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id, Shipment.shipper_id == auth_user.id)
        .one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment), code=status.HTTP_200_OK, msg="Shipment retrieved"
    )


@router.post("/calculateBaseRate")
def calculate_base_rate(
    shipment_base: ShipmentBase, auth_user: Shipper = Depends(auth_shipper)
) -> CustomORJSONResponse:
    route_info = calculate_route(shipment_base.pickup_facility, shipment_base.delivery_facility)
    if not route_info:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, msg="Cannot get route info.  Please check addresses"
        )

    if shipment_base.pickup_facility.country.lower() == "djibouti":
        if not in_range(route_info.origin_coords, DORALEH_COORDS):
            raise CustomHTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, msg="Origin is out of range, please contact customer service"
            )

    base_rate = get_initial_base_rate(shipment_base)
    if not base_rate:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Cannot determine rate.")

    return CustomORJSONResponse(
        ShipmentBaseRate(**shipment_base.model_dump(), base_rate=base_rate, route_info=route_info),
        code=status.HTTP_200_OK,
        msg="Base Rate Calculated",
    )


@router.post("")
def create_shipment(
    shipment_create: ShipmentCreate, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_shipper)
) -> CustomORJSONResponse:
    reference_number = generate_reference_number()
    shipment = Shipment(
        **shipment_create.model_dump(exclude_unset=True, exclude_none=True),
        reference_number=reference_number,
        shipping_status=ShippingStatus.NeedsAttention,
        created_by=1,
        updated_by=1,
    )
    shipment.activities = [
        ShipmentActivity(shipment_id=shipment.id, type=ShipmentActivityType.ShipmentCreated, created_by=1, updated_by=1)
    ]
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
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to update this shipment")

    if shipment.is_finalized:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment already finalized")

    shipment.pickup_facility = facility_update.pickup_facility
    shipment.delivery_facility = facility_update.delivery_facility

    sess.flush()
    shipment_resp = ShipmentSchema.model_validate(shipment)
    return CustomORJSONResponse(
        shipment_resp,
        code=status.HTTP_200_OK,
        msg="Shipment facilities updated",
    )


def escalate_notification(shipment: Shipment) -> None:
    try:
        send_email(
            CONFIG.MAIL_FROM,
            "Shipment Escalation",
            f"No transporter available for shipment {shipment.reference_number}.",
        )
    except Exception:
        logger.exception("Failed to send escalation email")


def send_dispatch_notification(shipment: Shipment, email_to: EmailStr, transporter_id: int) -> None:
    try:
        send_email(
            email_to,
            "New Shipment Available",
            f"Shipment {shipment.reference_number} requires your action.",
        )
    except Exception:
        logger.exception("Failed to send dispatch notification to transporter %s", transporter_id)


def dispatch_shipment(sess: Session, shipment: Shipment) -> None:
    """Assign a transporter based on driver and truck availability."""
    window_start = shipment.pickup_date - timedelta(days=7)
    window_end = shipment.pickup_date + timedelta(days=7)

    busy = (
        sess.query(Shipment.assigned_driver_id, Shipment.assigned_truck_id)
        .filter(
            Shipment.pickup_date.between(window_start, window_end),
            Shipment.shipping_status.in_([ShippingStatus.Upcoming, ShippingStatus.InProgress]),
            Shipment.assigned_driver_id.isnot(None),
            Shipment.assigned_truck_id.isnot(None),
        )
        .all()
    )

    busy_drivers = {b.assigned_driver_id for b in busy if b.assigned_driver_id is not None}
    busy_trucks = {b.assigned_truck_id for b in busy if b.assigned_truck_id is not None}

    driver_tids = {
        t_id
        for t_id, in (
            sess.query(Driver.transporter_id)
            .filter(
                Driver.status == DriverStatus.ACTIVE,
                Driver.is_verified.is_(True),
                Driver.id.not_in(busy_drivers),
            )
            .distinct()
        )
    }

    truck_tids = {
        t_id
        for t_id, in (
            sess.query(Truck.transporter_id)
            .filter(
                Truck.status == TruckStatus.ACTIVE,
                Truck.id.not_in(busy_trucks),
            )
            .distinct()
        )
    }

    candidate_ids = driver_tids.intersection(truck_tids)
    rejected_tids = {
        r.transporter_id
        for r in sess.query(ShipmentOffer.transporter_id).filter(
            ShipmentOffer.shipment_id == shipment.id,
            ShipmentOffer.response_status == ShipmentOfferStatus.REJECTED,
        )
    }

    candidate_ids -= rejected_tids

    if not candidate_ids:
        logger.info(f"No transporter available for shipment {shipment.id}")
        escalate_notification(shipment)
        return

    selected = (
        sess.query(DispatcherQueue)
        .options(joinedload(DispatcherQueue.transporter))
        .filter(DispatcherQueue.transporter_id.in_(candidate_ids))
        .order_by(
            nullsfirst(DispatcherQueue.last_dispatched_at.asc()),
            DispatcherQueue.transporter_id.asc(),
        )
        .first()
    )

    if not selected:
        logger.info(f"No transporter available on dispatcher queue for shipment: {shipment.id}")
        escalate_notification(shipment)
        return

    shipment.assigned_transporter_id = selected.transporter_id
    selected.last_dispatched_at = now_utc()

    offer = (
        sess.query(ShipmentOffer)
        .filter(
            ShipmentOffer.shipment_id == shipment.id,
            ShipmentOffer.transporter_id == selected.transporter_id,
        )
        .one_or_none()
    )
    if not offer:
        sess.add(
            ShipmentOffer(
                shipment_id=shipment.id,
                transporter_id=selected.transporter_id,
                offered_at=now_utc(),
                created_by=1,
                updated_by=1,
            )
        )
    else:
        offer.offered_at = now_utc()
        offer.response_status = None
        offer.response_at = None

    sess.flush()

    send_dispatch_notification(shipment, selected.transporter.company_email, selected.transporter_id)


@router.put("/{shipment_id}/finalize")
def finalize_shipment(
    shipment_id: UUID,
    shipment_details: ShipmentDetails,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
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

    shipment.activities.append(
        ShipmentActivity(shipment_id=shipment.id, type=ShipmentActivityType.MatchingCarrier, created_by=1, updated_by=1)
    )
    shipment.assignment_status = AssignmentStatus.Pending

    sess.flush()
    enqueue_job(
        "dispatch_shipment",
        {"shipment_id": str(shipment.id)},
    )
    enqueue_job(
        "check_shipment_offer",
        {"shipment_id": str(shipment.id)},
        delay_seconds=15 * 60,
    )

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="Shipment finalized and details updated",
    )


@router.put("/{shipment_id}/cancel")
def cancel_shipment(
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to update this shipment")

    if shipment.pickup_date - now_utc_date() < timedelta(days=1) and shipment.is_finalized:
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            msg="Finalized shipment cannot be canceled within 24 hours, "
            "please contact customer service for further assistance",
        )

    shipment.shipping_status = ShippingStatus.Canceled
    shipment.activities.append(
        ShipmentActivity(
            shipment_id=shipment.id, type=ShipmentActivityType.ShipmentCanceled, created_by=1, updated_by=1
        )
    )

    sess.flush()
    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="Shipment Canceled",
    )


@router.post("/{shipment_id}/bolDoc")
def upload_bol_docs(
    shipment_id: UUID,
    bol_doc: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to upload BOL")
    validate_file_type(bol_doc)

    file_name = "".join(bol_doc.filename.split(".")[:-1]) if bol_doc.filename else "bol"
    key = f"{shipment.id}/bol/{file_name}"
    try:
        client = s3.client()
        client.upload_file(bol_doc, key)
    except NoCredentialsError:
        logger.exception("No AWS credentials found")
        raise CustomHTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, msg="AWS credentials not found")
    except Exception as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))
    shipment.uploaded_bol = True
    sess.flush()

    return CustomORJSONResponse(
        code=status.HTTP_200_OK,
        msg="BOL uploaded",
    )


@router.get("/{shipment_id}/bolDoc")
def get_bol_doc(
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id
    else:
        authorized = False

    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to retrieve BOL")

    client = s3.client()
    key_prefix = f"{shipment.id}/bol"
    response = client.find_object_keys(key_prefix)

    try:
        sorted_contents = sorted(response.get("Contents", []), key=lambda x: x["LastModified"], reverse=True)
        file_key = sorted_contents[0]["Key"]
        presigned_url = client.get_presigned_url_read(file_key)

        return CustomORJSONResponse(BolDoc(doc_url=presigned_url), code=status.HTTP_200_OK, msg="BOL Retrieved")

    except Exception:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="No BOL found")


@router.post("/{shipment_id}/assignment", status_code=200)
def assign_driver_and_truck(
    shipment_id: UUID,
    assignment: Assignment,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=shipment_id, assigned_transporter_id=auth_user.id).first()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.assignment_status == AssignmentStatus.Accepted or shipment.shipping_status != ShippingStatus.Upcoming:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment is not allowed to be assigned")

    offer = (
        sess.query(ShipmentOffer)
        .filter(
            ShipmentOffer.shipment_id == shipment_id,
            ShipmentOffer.transporter_id == auth_user.id,
        )
        .one_or_none()
    )
    if (
        not offer
        or offer.response_status == ShipmentOfferStatus.ACCEPTED
        or now_utc() - offer.offered_at > timedelta(minutes=15)
    ):
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Invalid shipment offer")

    offer.response_status = ShipmentOfferStatus.ACCEPTED
    offer.response_at = now_utc()

    driver = sess.query(Driver).filter_by(id=assignment.driver_id, status=DriverStatus.ACTIVE).one_or_none()
    if not driver:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Not active driver found")

    truck = sess.query(Truck).filter_by(id=assignment.truck_id, status=TruckStatus.ACTIVE).one_or_none()
    if not truck:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Not active truck found")

    shipment.assigned_driver_id = assignment.driver_id
    shipment.assigned_truck_id = assignment.truck_id
    shipment.assignment_status = AssignmentStatus.Accepted
    shipment.transporter = auth_user
    shipment.driver = driver
    shipment.truck = truck

    sess.flush()

    return CustomORJSONResponse(
        TransporterShipment.model_validate(shipment), code=status.HTTP_200_OK, msg="Driver and truck assigned"
    )


@router.post("/{shipment_id}/reject", status_code=200)
def reject_shipment(
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=shipment_id, assigned_transporter_id=auth_user.id).first()

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.assignment_status == AssignmentStatus.Accepted or shipment.shipping_status != ShippingStatus.Upcoming:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment is not set to be rejected")

    if auth_user.id == shipment.assigned_transporter_id:
        shipment.assigned_transporter_id = None

    offer = (
        sess.query(ShipmentOffer)
        .filter(
            ShipmentOffer.shipment_id == shipment_id,
            ShipmentOffer.transporter_id == auth_user.id,
        )
        .one()
    )
    offer.response_status = ShipmentOfferStatus.REJECTED
    offer.response_at = now_utc()
    sess.flush()

    enqueue_job(
        "dispatch_shipment",
        {"shipment_id": str(shipment.id)},
    )

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Shipment rejected")


@router.post("/{shipment_id}/rating")
def rate_shipment(
    shipment_id: UUID,
    rating_data: ShipmentRating,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .options(
            joinedload(Shipment.activities),
            joinedload(Shipment.transporter),
            joinedload(Shipment.driver),
            joinedload(Shipment.truck),
        )
        .filter(Shipment.id == shipment_id)
        .one_or_none()
    )
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to rate")

    if shipment.shipping_status != ShippingStatus.Past:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment not completed")

    if shipment.rating is not None:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment already rated")

    shipment.rating = rating_data.rating
    shipment.review = rating_data.review
    sess.flush()

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="Shipment rated",
    )
