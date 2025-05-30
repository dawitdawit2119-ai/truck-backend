from datetime import datetime
from typing import Optional
from uuid import UUID

from src.schemas.common import CommonBaseModel


class DriverLocationBase(CommonBaseModel):
    lat: float
    lng: float
    shipment_id: Optional[UUID] = None
    recorded_at: datetime


class DriverLocationCreate(DriverLocationBase):
    pass


class DriverLocation(DriverLocationBase):
    id: int
    driver_id: int
