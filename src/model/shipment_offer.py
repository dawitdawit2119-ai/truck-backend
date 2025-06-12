from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import StringEnum


class ShipmentOfferStatus(Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class ShipmentOffer(Base):
    __tablename__ = "shipment_offers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shipment_id: Mapped[UUID] = mapped_column(ForeignKey("shipments.id"))
    transporter_id: Mapped[int] = mapped_column(ForeignKey("transporters.id"))
    response_status: Mapped[Optional[ShipmentOfferStatus]] = mapped_column(StringEnum(ShipmentOfferStatus))
    response_at: Mapped[Optional[datetime]]
    offered_at: Mapped[datetime]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
