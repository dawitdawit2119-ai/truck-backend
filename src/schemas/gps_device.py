from __future__ import annotations

from datetime import date
from datetime import datetime
from typing import Optional

from src.schemas.common import CommonBaseModel


class GpsDeviceRegister(CommonBaseModel):
    device_imei_number: str


class GpsDeviceResponse(CommonBaseModel):
    id: int
    external_device_id: str
    imei_number: str
    iccid: str

    device_name: Optional[str]
    device_model: Optional[str]
    device_version: Optional[str]

    factory_date: Optional[date]
    activate_date: Optional[date]
    expire_date: Optional[date]

    last_synced_at: datetime
    is_active: bool

    created_at: datetime
    updated_at: datetime
    created_by: int
    updated_by: int
