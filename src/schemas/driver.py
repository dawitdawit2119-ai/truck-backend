from datetime import datetime

from pydantic import EmailStr

from src.constants import DriverStatus
from src.schemas.common import CommonBaseModel
from src.schemas.summary import ShipmentSummary


class DriverBase(CommonBaseModel):
    transporter_id: int
    first_name: str
    last_name: str
    phone_number: str
    email: EmailStr
    driver_license_number: str


class DriverCreate(DriverBase):
    pass


class Driver(DriverBase):
    id: int
    status: DriverStatus
    shipments: list[ShipmentSummary] = []

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
