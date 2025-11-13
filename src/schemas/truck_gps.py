from __future__ import annotations

from typing import Optional

from src.schemas.common import CommonBaseModel


class TruckGpsAssignmentPayload(CommonBaseModel):
    truck_id: str
    gps_device_id: str


class TruckGpsUnAssignmentPayload(CommonBaseModel):
    truck_id: str
    gps_device_id: str
    unassigned_reason: Optional[str]
