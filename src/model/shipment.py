from __future__ import annotations

import typing
from datetime import date
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.constants import AssignmentStatus
from src.constants import LoadPriority
from src.constants import ShippingStatus
from src.constants import TruckType
from src.core.dt import now_utc
from src.model.base import Base
from src.model.base import PydanticJSONB
from src.model.base import StringEnum
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import RouteInfo
from src.schemas.shipment import ShipmentDetails

if typing.TYPE_CHECKING:
    from src.model.driver import Driver
    from src.model.shipment_activity import ShipmentActivity
    from src.model.shipment_gps_trajectory import ShipmentGpsTrajectory


class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[UUID] = mapped_column(
        PGUUID[UUID](as_uuid=True), primary_key=True, server_default=text("uuid_generate_v4()")
    )
    reference_number: Mapped[str]
    shipper_id: Mapped[UUID] = mapped_column(ForeignKey("shippers.id"))
    truck_type: Mapped[TruckType] = mapped_column(Integer)
    load_priority: Mapped[LoadPriority] = mapped_column(Integer)
    shipping_status: Mapped[ShippingStatus] = mapped_column(Integer)
    base_rate: Mapped[float]
    weights: Mapped[int]
    returning_container: Mapped[bool]
    pickup_date: Mapped[date]
    delivery_date: Mapped[date]
    route_info: Mapped[RouteInfo] = mapped_column(PydanticJSONB(RouteInfo), nullable=False)
    pickup_facility: Mapped[FacilityDetails] = mapped_column(PydanticJSONB(FacilityDetails), nullable=False)
    delivery_facility: Mapped[FacilityDetails] = mapped_column(PydanticJSONB(FacilityDetails), nullable=False)
    shipment_details: Mapped[ShipmentDetails] = mapped_column(PydanticJSONB(ShipmentDetails), nullable=False)
    is_finalized: Mapped[bool] = mapped_column(default=False)
    uploaded_bol: Mapped[bool] = mapped_column(default=False)
    assignment_status: Mapped[Optional[AssignmentStatus]] = mapped_column(StringEnum(AssignmentStatus))
    assigned_transporter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("transporters.id"))
    assigned_driver_id: Mapped[Optional[int]] = mapped_column(ForeignKey("drivers.id"))
    assigned_truck_id: Mapped[Optional[int]] = mapped_column(ForeignKey("trucks.id"))
    is_returning: Mapped[bool] = mapped_column(default=False)
    is_paid: Mapped[bool] = mapped_column(default=False)

    gps_trajectory: Mapped[list["ShipmentGpsTrajectory"]] = relationship(
        back_populates="shipment", uselist=True, lazy="selectin"
    )

    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    review: Mapped[Optional[str]] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    activities: Mapped[list["ShipmentActivity"]] = relationship(
        back_populates="shipment", uselist=True, lazy="selectin"
    )

    transporter: Mapped[Optional["Transporter"]] = relationship(back_populates="shipments", lazy="selectin")
    driver: Mapped[Optional["Driver"]] = relationship(
        back_populates="shipments", foreign_keys=[assigned_driver_id], lazy="selectin"
    )
    truck: Mapped[Optional["Truck"]] = relationship(back_populates="shipments", lazy="selectin")
    # locations: Mapped[list["DriverLocation"]] = relationship(back_populates="shipment", uselist=True, lazy="selectin")
