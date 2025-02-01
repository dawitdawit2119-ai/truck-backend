import random
import string

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from sqlalchemy.orm import Session

from src.constants import ShippingStatus
from src.core.db import get_session
from src.core.dt import now_utc_date
from src.middlewares.auth_user import auth_user
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.routers.responses import CustomORJSONResponse
from src.schemas.shipment import Shipment as ShipmentSchema
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentBaseRate
from src.schemas.shipment import ShipmentCreate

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


@router.post("/calculateBaseRate")
def calculate_base_rate(shipment_base: ShipmentBase) -> CustomORJSONResponse:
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
        shipping_status=ShippingStatus.Upcoming,
        created_by=1,
        updated_by=1
    )

    sess.add(shipment)
    sess.flush()

    return CustomORJSONResponse(
        ShipmentSchema.model_validate(shipment),
        code=status.HTTP_200_OK,
        msg="New Shipment Created",
    )
