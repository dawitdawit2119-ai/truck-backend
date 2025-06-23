from __future__ import annotations

from typing import Optional

from pydantic import EmailStr

from src.schemas.common import CommonBaseModel


class BDBase(CommonBaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: EmailStr
    phone_number: Optional[str] = None


class BDCreate(BDBase):
    account_password: str
    verification_code: int


class BD(BDBase):
    id: int
    referral_code: str
