from datetime import datetime
from uuid import UUID

from src.schemas.common import CommonBaseModel
from src.schemas.shipment import LatLng


class DriverLocationCreate(CommonBaseModel):
    shipment_id: UUID
    geometry: LatLng
    timestamp: datetime


class DriverLocation(CommonBaseModel):
    id: int
    driver_id: int
    shipment_id: UUID
    geometry: LatLng
    timestamp: datetime
