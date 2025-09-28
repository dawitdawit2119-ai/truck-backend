from __future__ import annotations

from uuid import UUID

from src.schemas.common import CommonBaseModel


class TelebirrOrderCreate(CommonBaseModel):
    shipment_id: UUID
    title: str
    amount: str


class TelebirrOrderResp(CommonBaseModel):
    raw_request: str
