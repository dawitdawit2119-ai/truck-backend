from __future__ import annotations

from src.schemas.common import CommonBaseModel


class TelebirrOrderCreate(CommonBaseModel):
    title: str
    amount: str


class TelebirrOrderResp(CommonBaseModel):
    raw_request: str
