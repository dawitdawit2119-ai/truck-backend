from datetime import datetime

from pydantic import EmailStr

from src.constants import DriverStatus
from src.schemas.common import CommonBaseModel
from src.schemas.shipment import TransporterShipment


class DriverBase(CommonBaseModel):
    transporter_id: int
    first_name: str
    last_name: str
    phone_number: str
    email: EmailStr
    driver_license_number: str


class DriverCreate(DriverBase):
    pass


class DriverUpdate(DriverBase):
    account_password: str


class TransporterDriver(DriverBase):
    id: int
    status: DriverStatus
    shipments: list[TransporterShipment] = []

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


class Driver(DriverBase):
    id: int
    status: DriverStatus

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
