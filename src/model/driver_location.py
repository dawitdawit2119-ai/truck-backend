from __future__ import annotations

import typing
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy import Index
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base

if typing.TYPE_CHECKING:
    from src.model.shipment import Shipment


class DriverLocation(Base):
    __tablename__ = "driver_locations"
    __table_args__ = (
        Index("ix_driver_locations_driver_recoreded_at", "driver_id", "recorded_at"),
        Index(
            "ix_driver_locations_shipment_recoreded_at",
            "shipment_id",
            "recorded_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"))
    shipment_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("shipments.id"), default=None)
    lat: Mapped[float] = mapped_column(nullable=False)
    lng: Mapped[float] = mapped_column(nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(default=now_utc)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    shipment: Mapped["Shipment"] = relationship(back_populates="locations", lazy="raise")
