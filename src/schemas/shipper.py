from __future__ import annotations

import re
from typing import Optional
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.schemas.common import CommonBaseModel
from src.schemas.common import CommonResp


class ShipperBase(CommonBaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: EmailStr
    phone_number: Optional[str] = None
    company_name: Optional[str] = None
    company_phone_number: Optional[str] = None
    company_email: Optional[EmailStr] = None
    company_address: Optional[str] = None


class ShipperCreate(ShipperBase):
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


class ShipperUpdate(ShipperBase):
    pass


class Shipper(ShipperBase):
    id: UUID
    is_verified: bool
    is_active: bool
    uploaded_verification_docs: Optional[bool]


class ShipperResp(CommonResp):
    shipper: Shipper | list[Shipper] = Field(alias="Shipper")


class VerificationFileUrl(CommonBaseModel):
    id_front: str
    id_back: str
    license_front: str
    license_back: str
    custom_license_front: str
    custom_license_back: str
    custome_business_certificate: str
