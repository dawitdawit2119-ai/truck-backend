from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base


class BusinessDeveloper(Base):
    __tablename__ = "business_developers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    first_name: Mapped[str]
    last_name: Mapped[str]
    email: Mapped[str]
    phone_number: Mapped[str]
    account_password: Mapped[str]
    referral_code: Mapped[str] = mapped_column(unique=True)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
