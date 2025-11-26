from __future__ import annotations

from typing import Optional

from src.schemas.common import CommonBaseModel


class TruckGpsAssignmentPayload(CommonBaseModel):
    truck_id: int
    gps_device_id: int


class TruckGpsUnAssignmentPayload(CommonBaseModel):
    truck_id: int
    gps_device_id: int
    unassigned_reason: Optional[str]
