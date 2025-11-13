from __future__ import annotations

import typing
from datetime import date
from datetime import datetime
from typing import List
from typing import Optional

from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base

if typing.TYPE_CHECKING:
    from src.model.truck_gps import TruckGpsAssignment


class GpsDevice(Base):
    __tablename__ = "gps_devices"

    id: Mapped[int] = mapped_column(primary_key=True)

    external_device_id: Mapped[str]
    imei_number: Mapped[str]

    iccid: Mapped[str]

    device_name: Mapped[Optional[str]]
    device_model: Mapped[Optional[str]]
    device_version: Mapped[Optional[str]]

    factory_date: Mapped[date]
    activate_date: Mapped[Optional[date]]
    expire_date: Mapped[date]

    last_synced_at: Mapped[datetime]

    is_active: Mapped[Optional[bool]] = mapped_column(default=True)
    is_deleted: Mapped[bool] = mapped_column(default=False)
    deleted_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column()
    created_by: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[int] = mapped_column(default=1)

    gps_assignments: Mapped[List["TruckGpsAssignment"]] = relationship(
        "TruckGpsAssignment", back_populates="gps_device"
    )
