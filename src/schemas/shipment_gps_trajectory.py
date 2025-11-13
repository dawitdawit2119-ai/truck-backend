from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import Optional
from uuid import UUID

from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng


class ShipmentGpsTrajectory(CommonBaseModel):
    id: UUID
    shipment_id: UUID
    truck_id: int
    gps_device_id: int
    imei_number: str
    latitude: float
    longitude: float
    speed: Optional[float]
    direction: Optional[int]
    gps_time: datetime
    coords: LatLng
    data_update_time: Optional[datetime]
    device_heartbeat_time: Optional[datetime]
    device_server_time: Optional[datetime]
    positioning_type: str
    precision_value: int

    is_online: bool
    is_moving: bool
    is_expired: bool

    device_status: dict[str, Any]
    device_values: dict[str, Any]
    device_description: dict[str, Any]

    device_status_raw: Optional[str]
    device_value_raw: Optional[str]
    device_description_raw: Optional[str]

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


class ShipmentGpsTrajectoryCreate(CommonBaseModel):
    shipment_id: UUID

    truck_id: int
    gps_device_id: int
    imei_number: str

    latitude: float
    longitude: float

    speed: Optional[float] = None

    direction: Optional[float] = None

    gps_time: datetime  # timestamp from the GPS device  -- from sys_time (device positioning time)
    data_update_time: Optional[datetime] = None  # From datetime (server receive time)
    device_heartbeat_time: Optional[datetime] = None  # From heart_time (last signal time)
    device_server_time: Optional[datetime] = None  # From server_time (system time)

    positioning_type: Optional[str] = None
    precision_value: Optional[int] = None

    battery_level: Optional[float] = None

    is_online: Optional[bool] = None
    is_moving: Optional[bool] = None
    is_expired: Optional[bool] = None

    device_status: Optional[dict[str, Any]] = None
    device_values: Optional[dict[str, Any]] = None
    device_description: Optional[dict[str, Any]] = None

    device_status_raw: Optional[str] = None
    device_value_raw: Optional[str] = None
    device_description_raw: Optional[str] = None


class ShipmentGpsTrajectoryResponse(ShipmentGpsTrajectoryCreate):
    id: UUID
    created_at: datetime
    updated_at: datetime
    # will add more
