from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from typing import Any
from typing import Optional
from uuid import UUID

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from geoalchemy2.shape import to_shape
from sqlalchemy import ForeignKey
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.schemas.common import LatLng

if TYPE_CHECKING:
    from src.model.gps_device import GpsDevice
    from src.model.shipment import Shipment
    from src.model.truck import Truck


class ShipmentGpsTrajectory(Base):
    __tablename__ = "shipment_gps_trajectory"

    id: Mapped[UUID] = mapped_column(
        PGUUID[UUID](as_uuid=True), primary_key=True, server_default=text("uuid_generate_v4()")
    )
    shipment_id: Mapped[UUID] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    truck_id: Mapped[int] = mapped_column(ForeignKey("trucks.id"), nullable=False)
    gps_device_id: Mapped[int] = mapped_column(ForeignKey("gps_devices.id"), nullable=False)

    imei_number: Mapped[str]

    latitude: Mapped[float] = mapped_column(DOUBLE_PRECISION, nullable=False)
    longitude: Mapped[float] = mapped_column(DOUBLE_PRECISION, nullable=False)

    speed: Mapped[Optional[float]]
    direction: Mapped[Optional[float]]

    gps_time: Mapped[datetime]  # Timestamp from the GPS device  -- From sys_time (device positioning time)
    data_update_time: Mapped[Optional[datetime]]  # From datetime (server receive time)
    device_heartbeat_time: Mapped[Optional[datetime]]  # From heart_time (last signal time)
    device_server_time: Mapped[Optional[datetime]]  # From server_time (system time)

    positioning_type: Mapped[str] = mapped_column(nullable=False)

    precision_value: Mapped[int]
    battery_level: Mapped[float]

    is_online: Mapped[bool]
    is_moving: Mapped[bool]
    is_expired: Mapped[bool]

    device_status: Mapped[dict[str, Any]] = mapped_column(JSONB)
    device_values: Mapped[dict[str, Any]] = mapped_column(JSONB)
    device_description: Mapped[dict[str, Any]] = mapped_column(JSONB)

    device_status_raw: Mapped[Optional[str]]
    device_value_raw: Mapped[Optional[str]]
    device_description_raw: Mapped[Optional[str]]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)

    created_by: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[int] = mapped_column(default=1)

    shipment: Mapped["Shipment"] = relationship("Shipment", back_populates="gps_trajectory", lazy="selectin")

    truck: Mapped["Truck"] = relationship("Truck")
    gps_device: Mapped["GpsDevice"] = relationship("GpsDevice")

    _coords_raw: Mapped[Any] = mapped_column(
        "coords",
        Geometry(geometry_type="POINT", srid=4326),
        nullable=False,
    )

    @property
    def coords(self) -> LatLng:
        # run ST_AsText or ST_AsGeoJSON on _coords_raw, parse into LatLng
        # e.g. session scalar here, or use GeoAlchemy2 shape tools:
        geom = to_shape(self._coords_raw)
        return LatLng(latitude=geom.y, longitude=geom.x)

    @coords.setter
    def coords(self, value: LatLng | dict[str, float]) -> None:
        if isinstance(value, LatLng):
            wkt = f"POINT({value.longitude} {value.latitude})"
            self._coords_raw = WKTElement(wkt, srid=4326)
        elif isinstance(value, dict):
            self._coords_raw = WKTElement(f"POINT({value['longitude']} {value['latitude']})", srid=4326)
        else:
            raise ValueError(f"LatLngGeometry only accepts LatLng (got {type(value)}).")
