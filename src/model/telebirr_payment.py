from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.model.shipment import Shipment


class TelebirrPayment(Base):
    __tablename__ = "telebirr_payments"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )
    shipment_id: Mapped[UUID] = mapped_column(ForeignKey("shipments.id"), index=True)
    app_id: Mapped[str]
    merch_code: Mapped[str]
    prepay_id: Mapped[str]
    merch_order_id: Mapped[str]
    trade_type: Mapped[str]
    trade_status: Mapped[Optional[str]]
    payment_order_id: Mapped[Optional[str]]
    total_amount: Mapped[str]
    trans_currency: Mapped[str]
    trade_end_time: Mapped[Optional[str]]
    trans_id: Mapped[Optional[str]]
    notify_time: Mapped[Optional[str]]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    shipment: Mapped["Shipment"] = relationship(lazy="raise")
