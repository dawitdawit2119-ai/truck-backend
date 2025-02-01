from __future__ import annotations

from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base


class VerificationCode(Base):
    __tablename__ = "verification_codes"
    __table_args__ = (UniqueConstraint("code", "email", "expires_at", name="login_email_un"),)

    code: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]
    code_type: Mapped[int]
    expires_at: Mapped[datetime]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
