from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.schemas.common import CommonBaseModel


class GpsDeviceResponse(CommonBaseModel):
    id: int
    external_device_id: str
    imei_number: str

    device_name: Optional[str]
    device_model: Optional[str]

    expire_date: Optional[datetime]

    last_synced_at: datetime
    is_active: bool

    created_at: datetime
    updated_at: datetime
    created_by: int
    updated_by: int
