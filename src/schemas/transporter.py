import re

from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.constants import TransporterStatus
from src.schemas.common import CommonBaseModel
from src.schemas.shipment import TransporterShipment


class TransporterBase(CommonBaseModel):
    first_name: str
    last_name: str
    phone_number: str
    company_name: str
    company_phone_number: str
    company_email: EmailStr
    company_address: str
    insurance_policy_number: str


class TransporterCreate(TransporterBase):
    account_password: str = Field(
        description="Password must be at least 8 characters long, "
        "contain at least one number, one letter, and "
        "one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
    )
    verification_code: int

    @field_validator("account_password")
    @classmethod
    def password_validation(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(char.isdigit() for char in value):
            raise ValueError("Password must contain at least one number")
        if not any(char.isalpha() for char in value):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"[~!@#$%^&*_+-=]", value):
            raise ValueError(
                "Password must contain at least one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
            )
        return value


class TransporterUpdate(TransporterBase):
    pass


class Transporter(TransporterBase):
    id: int
    status_id: TransporterStatus
    shipments: list[TransporterShipment] = []


class TransporterNoShipments(TransporterBase):
    id: int
    status_id: TransporterStatus
