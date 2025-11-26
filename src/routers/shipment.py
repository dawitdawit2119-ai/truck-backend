from __future__ import annotations

import math
import random
import string
from datetime import timedelta
from typing import Optional
from typing import Type
from typing import Union
from uuid import UUID

from botocore.exceptions import NoCredentialsError
from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Query
from fastapi import UploadFile
from fastapi import status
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
from src.core.config import Env
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.dt import now_utc_date
from src.core.exceptions import CustomHTTPException
from src.core.str import convert_pascal_to_snake
from src.jobs.queue import enqueue_job
from src.middlewares.auth_user import auth_shipper
from src.middlewares.auth_user import auth_user
from src.model.address_book_entry import AddressBookEntry
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_activity import ShipmentActivity
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipment import Assignment
from src.schemas.shipment import BolDoc
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import PDFGenerateRequest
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
from src.services.dispatch_shipment import DELAY_MINUTES
from src.services.file_validation import ensure_allowed

ALLOWED_CONTENT_TYPES = {"application/pdf"}
RATE_CHECK_LIMIT = 1  # SET 1 MINUTE FOR RATE CHECK FREQUENCY

router = APIRouter(
    prefix="/shipments",
    tags=["shipments"],
)


def validate_file_type(file: UploadFile) -> str:
    try:
        return ensure_allowed(file, ALLOWED_CONTENT_TYPES)
    except ValueError as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))


UNIT_RATE = 350000 if CONFIG.ENV is Env.PROD else 1000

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
    q: str = Query(..., description="Search shipments by reference number"),
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:
    base_query = sess.query(Shipment).options(
        joinedload(Shipment.activities),
        joinedload(Shipment.transporter),
        joinedload(Shipment.driver),
        joinedload(Shipment.truck),
    )
    response_schema: Type[CommonBaseModel]
    if isinstance(auth_user_obj, Shipper):
        query = base_query.filter(
            Shipment.shipper_id == auth_user_obj.id,
            Shipment.reference_number.ilike(f"%{q}%"),
        )
        response_schema = ShipmentSchema
    elif isinstance(auth_user_obj, Transporter):
        query = base_query.filter(
            Shipment.assigned_transporter_id == auth_user_obj.id,
            Shipment.reference_number.ilike(f"%{q}%"),
        )
        response_schema = TransporterShipment
    else:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")

    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())
    raw_params = page_params.to_raw_params()
    shipments = query.offset(raw_params.offset).limit(raw_params.limit).all()

    return CustomORJSONResponse(
        [response_schema.model_validate(s) for s in shipments],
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
    if not auth_user.is_verified:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Unverified shipper")

    if auth_user.rate_checked_at and auth_user.rate_checked_at + timedelta(minutes=RATE_CHECK_LIMIT) > now_utc():
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, msg="Too many requests, try again later"
        )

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

    auth_user.rate_checked_at = now_utc()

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

    shipment.activities.append(
        ShipmentActivity(shipment_id=shipment.id, type=ShipmentActivityType.MatchingCarrier, created_by=1, updated_by=1)
    )
    shipment.assignment_status = AssignmentStatus.Pending

    sess.flush()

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
    ext = validate_file_type(bol_doc)

    # Rename: avoid using user-provided filename; use a fixed logical name
    key = f"{shipment.id}/bol/bol"
    try:
        client = s3.client()
        client.upload_file(bol_doc, key, ext)
    except NoCredentialsError:
        logger.exception("No AWS credentials found")
        raise CustomHTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, msg="AWS credentials not found")
    except Exception as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))
    shipment.uploaded_bol = True
    sess.flush()
    enqueue_job(
            "verify_bol_docs",
            {
                "shipment_id": str(shipment.id),
                "bol_key": f"{key}.{ext}",
            },
        )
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
        or now_utc() - offer.offered_at > timedelta(minutes=DELAY_MINUTES)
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

    accepted_offer = (
        sess.query(ShipmentOffer)
        .filter(ShipmentOffer.shipment_id == shipment_id, ShipmentOffer.response_status == ShipmentOfferStatus.ACCEPTED)
        .first()
    )
    if not accepted_offer:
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


@router.post("/generate/invoice")
def trigger_invoice_generation(
    req: PDFGenerateRequest,
    auth_user: Shipper = Depends(auth_shipper),
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter(Shipment.id == req.shipment_id).one_or_none()

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found.")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to generate an invoice for this shipment."
        )

    enqueue_job("generate_invoice", {"shipment_id": str(req.shipment_id)})
    logger.info(f"[PDF] Invoice generation triggered for shipment={req.shipment_id}")

    return CustomORJSONResponse(
        code=status.HTTP_200_OK,
        msg="Your invoice is being generated. Please check your email shortly.",
    )


@router.post("/generate/receipt")
def trigger_receipt_generation(
    req: PDFGenerateRequest,
    auth_user: Shipper = Depends(auth_shipper),
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter(Shipment.id == req.shipment_id).one_or_none()

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found.")

    if shipment.shipper_id != auth_user.id:
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized to generate a receipt for this shipment."
        )

    enqueue_job("generate_receipt", {"shipment_id": str(req.shipment_id)})
    logger.info(f"[PDF] Receipt generation triggered for shipment={req.shipment_id}")

    return CustomORJSONResponse(
        code=status.HTTP_200_OK,
        msg="Your receipt is being generated. Please check your email shortly.",
    )
