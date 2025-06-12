from __future__ import annotations

from datetime import datetime
from uuid import UUID

from src.constants import ShipmentActivityType
from src.schemas.common import CommonBaseModel


class ShipmentActivityBase(CommonBaseModel):
    type: ShipmentActivityType
    description: str | None = None


class ShipmentActivity(ShipmentActivityBase):
    id: UUID

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
