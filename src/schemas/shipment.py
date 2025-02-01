from datetime import date
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field

from src.constants import LoadPriority
from src.constants import TruckType
from src.schemas.common import CommonBaseModel


class FacilityDetails(CommonBaseModel):
    name: str
    address: str
    contact_name: str
    contact_phone_number: str
    contact_email: EmailStr
    scheduling_preference: str = Field(
        description="appointment scheduled: 10:00 AM Jan 1st, 2025 or first come first served"
    )
    notes: Optional[str] = None


# class PickupDetail(Facility):
#     pickup_number: str


# class DropoffDetail(Facility):
#     dropoff_number: str


class ShipmentBase(CommonBaseModel):
    shipper_id: UUID
    truck_type: TruckType = Field(description="Options: 1-Flatbed, 2-Trailer.")
    pickup_city: str
    delivery_city: str
    load_priority: LoadPriority = Field(description="Options: 1-Low, 2-Normal, 3-High.")


class ShipmentBaseRate(ShipmentBase):
    base_rate: float
    duration: int


class ShipmentCreate(ShipmentBase):
    base_rate: float
    pickup_date: date
    delivery_date: date
    pickup_facility: Optional[FacilityDetails] = None
    delivery_facility: Optional[FacilityDetails] = None


class Shipment(ShipmentBase):
    id: UUID
    shipping_status: int
    base_rate: float
    pickup_date: date
    delivery_date: date
    pickup_facility: Optional[FacilityDetails] = None
    delivery_facility: Optional[FacilityDetails] = None
    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


# class ShipmentResp(CommonBaseModel):
#     shipment: Shipment
#     pickup_facility: Optional[FacilityDetails] = None
#     delivery_facility: Optional[FacilityDetails] = None
