from datetime import date
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import ConfigDict
from pydantic import EmailStr
from pydantic import Field

from src.constants import LoadPriority
from src.constants import TruckType
from src.schemas.common import CommonBaseModel


class AddressBase(CommonBaseModel):
    country: str
    region: str


class FacilityDetails(CommonBaseModel):
    country: str
    region: str
    name: Optional[str] = None
    address: Optional[str] = None
    contact_name: Optional[str] = None
    contact_phone_number: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    scheduling_preference: Optional[str] = Field(
        description="appointment scheduled: 10:00 AM Jan 1st, 2025 or first come first served", default=None
    )
    notes: Optional[str] = None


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
    weights: float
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


class ShipmentBaseRate(ShipmentBase):
    base_rate: float
    duration: int


class ShipmentCreate(ShipmentBase):
    base_rate: float
    pickup_date: date
    delivery_date: date


class Shipment(ShipmentBase):
    id: UUID
    reference_number: str
    shipping_status: int
    base_rate: float
    pickup_date: date
    delivery_date: date
    pickup_facility: FacilityDetails
    delivery_facility: FacilityDetails
    shipment_details: Optional[ShipmentDetails] = None
    is_finalized: bool

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


class ShipmentCount(CommonBaseModel):
    total: int
    needs_attention: int
    in_progress: int
    past: int
    canceled: int
    upcoming: int
