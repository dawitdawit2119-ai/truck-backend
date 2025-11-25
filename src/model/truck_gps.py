from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.model.gps_device import GpsDevice
from src.model.truck import Truck


class TruckGpsAssignment(Base):
    __tablename__ = "truck_gps_assignments"

    assignment_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    truck_id: Mapped[int] = mapped_column(ForeignKey("trucks.id"))
    gps_device_id: Mapped[int] = mapped_column(ForeignKey("gps_devices.id"))

    assigned_at: Mapped[datetime] = mapped_column(default=now_utc)
    unassigned_at: Mapped[Optional[datetime]]

    is_active: Mapped[bool] = mapped_column(default=True)

    unassigned_reason: Mapped[Optional[str]]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)

    created_by: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[int] = mapped_column(default=1)
    truck: Mapped["Truck"] = relationship("Truck", back_populates="gps_assignments")
    gps_device: Mapped["GpsDevice"] = relationship("GpsDevice", back_populates="gps_assignments")
