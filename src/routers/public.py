from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Request
from fastapi import status
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.model.shipment import Shipment
from src.model.shipment_activity import ShipmentActivity
from src.routers.responses import CustomORJSONResponse
from src.schemas.shipment import ShipmentPublicActivity
from src.schemas.shipment import ShipmentPublicFacility
from src.schemas.shipment import ShipmentPublicStatus
from src.services.rate_limit import enforce_public_shipment_status_rate
from src.constants.shipment import ShippingStatus

router = APIRouter(
    prefix="/public",
    tags=["public"],
)


def _first_ip_from_header(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    for candidate in value.split(","):
        ip = candidate.strip()
        if ip:
            return ip
    return None


def _client_ip(request: Request) -> str:
    forwarded = _first_ip_from_header(request.headers.get("x-forwarded-for"))
    if forwarded:
        return forwarded
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@router.get("/shipments/{reference_number}")
def get_public_shipment_status(
    reference_number: str,
    request: Request,
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:
    client_ip = _client_ip(request)
    enforce_public_shipment_status_rate(client_ip)

    shipment = (
        sess.query(Shipment)
        .options(joinedload(Shipment.activities))
        .filter(Shipment.reference_number == reference_number)
        .one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    latest_activity = _latest_activity(shipment.activities)
    print("check shipping status", shipment.shipping_status)
    response = ShipmentPublicStatus(
        reference_number=shipment.reference_number,
        # shipping_status=shipment.shipping_status,
        shipping_status_label=ShippingStatus(shipment.shipping_status).name,
        pickup_date=shipment.pickup_date,
        delivery_date=shipment.delivery_date,
        origin=ShipmentPublicFacility(
            country=shipment.pickup_facility.country,
            region=shipment.pickup_facility.region,
        ),
        destination=ShipmentPublicFacility(
            country=shipment.delivery_facility.country,
            region=shipment.delivery_facility.region,
        ),
        latest_activity=latest_activity,
    )
    return CustomORJSONResponse(response, code=status.HTTP_200_OK, msg="Shipment status retrieved")


def _latest_activity(activities: list[ShipmentActivity]) -> Optional[ShipmentPublicActivity]:
    if not activities:
        return None
    activity = max(activities, key=lambda a: a.created_at)
    activity_type = activity.type.value if hasattr(activity.type, "value") else str(activity.type)
    return ShipmentPublicActivity(
        type=activity_type,
        description=activity.description,
        occurred_at=activity.created_at,
    )
