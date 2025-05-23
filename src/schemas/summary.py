from uuid import UUID

from src.constants import ShippingStatus
from src.schemas.common import CommonBaseModel


class DriverInfo(CommonBaseModel):
    id: int
    first_name: str
    last_name: str


class TransporterInfo(CommonBaseModel):
    id: int
    company_name: str


class TruckInfo(CommonBaseModel):
    id: int
    vin: str


class ShipmentSummary(CommonBaseModel):
    id: UUID
    reference_number: str
    shipping_status: ShippingStatus

