from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import StringEnum
from src.model.shipment import Shipment
from src.model.transporter import Transporter


class ShipmentOfferResponseStatus:
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class ShipmentOffer(Base):
    __tablename__ = "shipment_offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[UUID] = mapped_column(ForeignKey("shipments.id"))
    transporter_id: Mapped[int] = mapped_column(ForeignKey("transporters.id"))
    response_status: Mapped[Optional[ShipmentOfferResponseStatus]] = mapped_column(
        StringEnum(ShipmentOfferResponseStatus)
    )
    response_at: Mapped[Optional[datetime]]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    shipment: Mapped["Shipment"] = relationship(back_populates="offers", lazy="raise")
    transporter: Mapped["Transporter"] = relationship(back_populates="shipment_offers", lazy="raise")
