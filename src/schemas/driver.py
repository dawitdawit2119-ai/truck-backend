from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.constants import DriverStatus
from src.schemas.common import CommonBaseModel
from src.schemas.common import validate_password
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
    account_password: str = Field(
        description="Password must be at least 8 characters long, "
        "contain at least one number, one letter, and "
        "one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
    )

    @field_validator("account_password")
    @classmethod
    def password_validation(cls, value: str) -> str:
        return validate_password(value)


class TransporterDriver(DriverBase):
    id: int
    status: DriverStatus
    shipments: list[TransporterShipment] = []
    is_verified: bool
    active_shipment_id: Optional[UUID] = None

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


class Driver(DriverBase):
    id: int
    status: DriverStatus
    is_verified: bool
    active_shipment_id: Optional[UUID] = None

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
