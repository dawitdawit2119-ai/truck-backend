from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base


class AccountVerification(Base):
    __tablename__ = "account_verifications"
    # __table_args__ = (UniqueConstraint("token", name="account_verifications_token_un"),)

    token: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("shippers.id"))
    expires_at: Mapped[datetime]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
