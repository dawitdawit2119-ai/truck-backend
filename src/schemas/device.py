from __future__ import annotations

from typing import Union
from uuid import UUID

from src.schemas.common import CommonBaseModel


class DeviceBase(CommonBaseModel):
    user_id: Union[int, UUID, str]
    platform: str
    fcm_token: str


class DeviceCreate(DeviceBase):
    pass


class Device(DeviceBase):
    id: int
