from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng


class DriverLocationBase(CommonBaseModel):
    coords: LatLng
    shipment_id: Optional[UUID] = None
    recorded_at: datetime


class DriverLocationCreate(DriverLocationBase):
    pass


class DriverLocation(DriverLocationBase):
    id: int
    driver_id: int


class ShipmentPath(CommonBaseModel):
    encoded_polyline: str
    point_count: int
    length_meters: float
