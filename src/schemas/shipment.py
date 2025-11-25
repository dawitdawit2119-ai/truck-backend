from __future__ import annotations

from datetime import date
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import ConfigDict
from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.constants import AssignmentStatus
from src.constants import LoadPriority
from src.constants import ShippingStatus
from src.constants import TruckType
from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng
from src.schemas.shipment_activity import ShipmentActivity
from src.schemas.summary import DriverInfo
from src.schemas.summary import TransporterInfo
from src.schemas.summary import TruckInfo


class FacilityDetails(CommonBaseModel):
    country: str
    region: str
    name: Optional[str] = None
    address: str
    contact_name: Optional[str] = None
    contact_phone_number: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    scheduling_preference: Optional[str] = Field(
        description="appointment scheduled: 10:00 AM Jan 1st, 2025 or first come first served", default=None
    )
    notes: Optional[str] = None

    @field_validator("*", mode="before")
    @classmethod
    def strip_strings(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class ShipmentFacilityUpdate(CommonBaseModel):
    pickup_facility: FacilityDetails
    delivery_facility: FacilityDetails


class PackagingType(Enum):
    Container = "Container"
    Pallet = "Pallet"


class PackagingDetails(CommonBaseModel):
    model_config = ConfigDict(use_enum_values=True)

    packaging_type: PackagingType
    amount: int


class ShipmentDetails(CommonBaseModel):
    customer_reference_number: str
    bill_of_lading_number: str
    commodity: str
    packaging: PackagingDetails
    pickup_number: str
    delivery_number: str


class ShipmentBase(CommonBaseModel):
    shipper_id: UUID
    truck_type: TruckType = Field(description="Options: 1-Flatbed, 2-Trailer.")
    pickup_facility: FacilityDetails
    delivery_facility: FacilityDetails
    load_priority: LoadPriority = Field(description="Options: 1-Low, 2-Normal, 3-High.")
    weights: int
    returning_container: bool


class RouteInfo(CommonBaseModel):
    """
    Object representing route details including distance (km) and driving duration (days: 8 working hours per day).
    """

    origin_coords: LatLng
    destination_coords: LatLng
    distance: float
    duration: int


class ShipmentRouteInfo(ShipmentBase):
    route_info: RouteInfo


class ShipmentBaseRate(ShipmentBase):
    base_rate: int
    route_info: RouteInfo


class ShipmentCreate(ShipmentBaseRate):
    pickup_date: date
    delivery_date: date


class TransporterShipment(ShipmentBase):
    id: UUID
    reference_number: str
    base_rate: float
    shipping_status: ShippingStatus
    pickup_date: date
    delivery_date: date
    shipment_details: Optional[ShipmentDetails] = None
    uploaded_bol: bool
    assignment_status: Optional[AssignmentStatus]
    assigned_transporter_id: Optional[int]
    assigned_driver_id: Optional[int]
    assigned_truck_id: Optional[int]
    is_returning: bool

    driver: Optional[DriverInfo] = None
    truck: Optional[TruckInfo] = None
    rating: Optional[int] = None
    review: Optional[str] = None


class DriverShipment(ShipmentBase):
    id: UUID
    reference_number: str
    shipping_status: ShippingStatus
    pickup_date: date
    delivery_date: date
    shipment_details: Optional[ShipmentDetails] = None
    uploaded_bol: bool
    is_returning: bool

    assigned_driver_id: Optional[int]
    assigned_truck_id: Optional[int]

    truck: Optional[TruckInfo] = None
    rating: Optional[int] = None
    review: Optional[str] = None


class Shipment(ShipmentBase):
    id: UUID
    reference_number: str
    shipping_status: ShippingStatus
    base_rate: float
    pickup_date: date
    delivery_date: date
    shipment_details: Optional[ShipmentDetails] = None
    is_finalized: bool
    uploaded_bol: bool
    assignment_status: Optional[AssignmentStatus]
    assigned_transporter_id: Optional[int]
    assigned_driver_id: Optional[int]
    assigned_truck_id: Optional[int]
    is_returning: bool
    is_paid: bool

    transporter: Optional[TransporterInfo] = None
    driver: Optional[DriverInfo] = None
    truck: Optional[TruckInfo] = None

    rating: Optional[int] = None
    review: Optional[str] = None

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime

    activities: Optional[list[ShipmentActivity]] = []
    # locations: Optional[list[DriverLocation]] = []


class ShipmentCount(CommonBaseModel):
    total: int
    needs_attention: int
    in_progress: int
    past: int
    canceled: int
    upcoming: int


class BolDoc(CommonBaseModel):
    doc_url: str


class Assignment(CommonBaseModel):
    driver_id: int
    truck_id: int


class ShipmentRating(CommonBaseModel):
    rating: int
    review: str | None = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError("Rating must be between 1 and 5")
        return v


class ShipmentPublicFacility(CommonBaseModel):
    country: str
    region: str


class ShipmentPublicActivity(CommonBaseModel):
    type: str
    description: Optional[str] = None
    occurred_at: datetime


class ShipmentPublicStatus(CommonBaseModel):
    reference_number: str
    # shipping_status: ShippingStatus
    shipping_status_label: str
    pickup_date: date
    delivery_date: date
    origin: ShipmentPublicFacility
    destination: ShipmentPublicFacility
    latest_activity: Optional[ShipmentPublicActivity] = None


class PDFGenerateRequest(CommonBaseModel):
    shipment_id: UUID
