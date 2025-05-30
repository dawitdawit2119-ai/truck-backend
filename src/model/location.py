from __future__ import annotations

import typing
from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.dt import now_utc
from src.model.base import Base, PydanticJSONB
from src.schemas.shipment import LatLng

if typing.TYPE_CHECKING:
    from src.model.driver import Driver
    from src.model.shipment import Shipment


class DriverLocation(Base):
    __tablename__ = "driver_locations"
    __table_args__ = (
        Index("ix_driver_locations_driver_timestamp", "driver_id", "timestamp"),
        Index(
            "ix_driver_locations_shipment_timestamp",
            "shipment_id",
            "timestamp",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"))
    shipment_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("shipments.id"))
    geometry: Mapped[LatLng] = mapped_column(PydanticJSONB(LatLng))
    timestamp: Mapped[datetime] = mapped_column(default=now_utc)

    driver: Mapped["Driver"] = relationship(back_populates="locations", lazy="raise")
    shipment: Mapped["Shipment"] = relationship(back_populates="locations", lazy="raise")
