from __future__ import annotations

from datetime import date
from datetime import datetime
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


class BDTransporterInfo(CommonBaseModel):
    id: int
    company_name: str
    company_phone_number: str
    company_email: EmailStr
    company_address: str
    trucks_count: int


class BDCommission(CommonBaseModel):
    total_trucks: int
    commission_rate: float


class BDPayout(CommonBaseModel):
    id: int
    payout_month: date
    commission_rate: float
    total_amount: float
    paid_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class BDPayoutSummary(CommonBaseModel):
    current_month_payout: float
    total_payout: float
