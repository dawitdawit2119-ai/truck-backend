from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.constants import DriverStatus
from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import StringEnum
from src.model.shipment import Shipment
from src.model.transporter import Transporter


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str]
    last_name: Mapped[str]
    phone_number: Mapped[str]
    email: Mapped[str]
    driver_license_number: Mapped[str]
    transporter_id: Mapped[int] = mapped_column(ForeignKey("transporters.id"))
    status: Mapped[DriverStatus] = mapped_column(StringEnum(DriverStatus), default=DriverStatus.REGISTERED)
    is_verified: Mapped[bool] = mapped_column(default=False)

    account_password: Mapped[str] = mapped_column(
        nullable=False, default="$2b$12$ZInw3.pV6vbTfRzSkONfq.QOczoRDlwvGlT8DINSCM0Vqp1nvy.HK"
    )

    active_shipment_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("shipments.id"), default=None
    )

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    transporter: Mapped["Transporter"] = relationship(back_populates="drivers", lazy="raise")
    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="driver", foreign_keys=[Shipment.assigned_driver_id], uselist=True, lazy="selectin"
    )
    active_shipment: Mapped[Optional["Shipment"]] = relationship(
        foreign_keys=[active_shipment_id],
        uselist=False,
        post_update=True,  # helps with backrefs when two FKs point at each other
        lazy="selectin",
    )
