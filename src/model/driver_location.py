from __future__ import annotations

import typing
from datetime import datetime
from typing import Any
from typing import Optional
from uuid import UUID

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from geoalchemy2.shape import to_shape
from sqlalchemy import ForeignKey
from sqlalchemy import Index
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.schemas.shipment import LatLng

if typing.TYPE_CHECKING:
    from src.model.shipment import Shipment


class DriverLocation(Base):
    __tablename__ = "driver_locations"
    __table_args__ = (
        Index("ix_driver_locations_driver_recoreded_at", "driver_id", "recorded_at"),
        Index("ix_driver_locations_shipment_recoreded_at", "shipment_id", "recorded_at"),
        Index("driver_locations_coords_idx", "coords", postgresql_using="gist"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"))
    shipment_id: Mapped[Optional[UUID]] = mapped_column(PGUUID(as_uuid=True), ForeignKey("shipments.id"), default=None)

    recorded_at: Mapped[datetime] = mapped_column(default=now_utc)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    shipment: Mapped["Shipment"] = relationship(back_populates="locations", lazy="raise")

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
