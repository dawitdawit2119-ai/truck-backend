from __future__ import annotations

from uuid import UUID

from src.schemas.common import CommonBaseModel


class TelebirrOrderPayload(CommonBaseModel):
    payment_url: str


class TelebirrOrderCreate(CommonBaseModel):
    shipment_id: UUID
    title: str
    amount: str


class TelebirrOrderResp(CommonBaseModel):
    raw_request: str


class TelebirrCallbackData(CommonBaseModel):
    notify_url: str
    appid: str
    notify_time: str
    merch_code: str
    merch_order_id: str
    payment_order_id: str
    total_amount: str
    trans_id: str
    trans_currency: str
    trade_status: str
    trans_end_time: str
    sign: str
    sign_type: str
