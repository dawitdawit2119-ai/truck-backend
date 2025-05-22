from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Integer
from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import StringEnum


class VerificationCode(Base):
    __tablename__ = "verification_codes"
    __table_args__ = (UniqueConstraint("code", "email", "user_type", "expires_at"),)

    code: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]
    user_type: Mapped[Optional[UserType]] = mapped_column(StringEnum(UserType))
    code_type: Mapped[VerificationCodeType] = mapped_column(Integer)
    expires_at: Mapped[datetime]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
