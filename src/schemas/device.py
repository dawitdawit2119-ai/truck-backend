from __future__ import annotations

from uuid import UUID
from typing import Union

from src.constants import DevicePlatform, UserType
from src.schemas.common import CommonBaseModel


class DeviceBase(CommonBaseModel):
    user_id: Union[int, UUID, str]
    user_type: UserType
    platform: DevicePlatform
    fcm_token: str


class DeviceCreate(DeviceBase):
    pass


class Device(DeviceBase):
    id: int
