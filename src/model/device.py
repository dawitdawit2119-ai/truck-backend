from __future__ import annotations

from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.constants import DevicePlatform, UserType
from src.core.dt import now_utc
from src.model.base import Base, StringEnum


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (UniqueConstraint("user_type", "platform", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str]
    user_type: Mapped[UserType] = mapped_column(StringEnum(UserType))
    platform: Mapped[DevicePlatform] = mapped_column(StringEnum(DevicePlatform))
    fcm_token: Mapped[str]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
