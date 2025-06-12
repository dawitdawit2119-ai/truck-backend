from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Enum
from sqlalchemy import ForeignKey
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.constants import ShipmentActivityType
from src.core.dt import now_utc
from src.model.base import Base
from src.model.shipment import Shipment


class ShipmentActivity(Base):
    __tablename__ = "shipment_activities"

    id: Mapped[UUID] = mapped_column(
        PGUUID[UUID](as_uuid=True), primary_key=True, server_default=text("uuid_generate_v4()")
    )
    shipment_id: Mapped[UUID] = mapped_column(ForeignKey("shipments.id"))
    type: Mapped[str] = mapped_column(Enum(ShipmentActivityType), nullable=False)
    description: Mapped[str] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    shipment: Mapped["Shipment"] = relationship(back_populates="activities", lazy="raise")
