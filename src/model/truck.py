from __future__ import annotations

import typing
from datetime import date
from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.constants import TruckStatus
from src.constants import TruckType
from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import StringEnum

if typing.TYPE_CHECKING:
    from src.model.gps_device import GpsDevice
    from src.model.shipment import Shipment
    from src.model.transporter import Transporter
    from src.model.truck_gps import TruckGpsAssignment


class Truck(Base):
    __tablename__ = "trucks"

    id: Mapped[int] = mapped_column(primary_key=True)
    truck_type: Mapped[TruckType] = mapped_column(Integer)
    vin: Mapped[str] = mapped_column(unique=True)
    plate_number: Mapped[str] = mapped_column(unique=True)
    registration_date: Mapped[date] = mapped_column(nullable=False)
    gov_id: Mapped[Optional[str]]

    make: Mapped[Optional[str]]
    model: Mapped[Optional[str]]
    year: Mapped[Optional[int]]
    color: Mapped[Optional[str]]
    capacity_quintal: Mapped[int]
    status: Mapped[TruckStatus] = mapped_column(StringEnum(TruckStatus), nullable=False, default=TruckStatus.INACTIVE)
    libre_key: Mapped[Optional[str]]

    transporter_id: Mapped[int] = mapped_column(ForeignKey("transporters.id"))

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    transporter: Mapped["Transporter"] = relationship(back_populates="trucks", lazy="raise")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="truck", uselist=True, lazy="selectin")
    gps_assignments: Mapped[list["TruckGpsAssignment"]] = relationship("TruckGpsAssignment", back_populates="truck")

    @property
    def active_gps(self) -> GpsDevice | None:
        """Return the currently active GPS device assigned to this truck."""
        for assignment in self.gps_assignments:
            if assignment.is_active:
                return assignment.gps_device
        return None

    @property
    def active_assignment(self) -> TruckGpsAssignment | None:
        "Return the currently active Truck Gps Assignmnet"
        for assignment in self.gps_assignments:
            if assignment.is_active:
                return assignment
        return None
