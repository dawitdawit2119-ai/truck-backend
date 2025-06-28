from __future__ import annotations

from datetime import date
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base


class BusinessDeveloperPayout(Base):
    __tablename__ = "business_developer_payouts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    bd_id: Mapped[int] = mapped_column(ForeignKey("business_developers.id"))
    payout_month: Mapped[date]
    commission_rate: Mapped[float]
    total_amount: Mapped[float]
    paid_at: Mapped[datetime | None]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
