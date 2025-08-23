from __future__ import annotations

import re

from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.constants import TransporterStatus
from src.schemas.common import CommonBaseModel
from src.schemas.common import validate_password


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
    referral_code: str | None = None
    account_password: str = Field(
        description="Password must be at least 8 characters long, "
        "contain at least one number, one letter, and "
        "one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
    )
    verification_code: int

    @field_validator("account_password")
    @classmethod
    def password_validation(cls, value: str) -> str:
        return validate_password(value)


class TransporterUpdate(TransporterBase):
    pass


class Transporter(TransporterBase):
    id: int
    status_id: TransporterStatus
