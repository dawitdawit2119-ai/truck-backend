from __future__ import annotations

from src.schemas.common import CommonBaseModel


class DriverInfo(CommonBaseModel):
    first_name: str
    last_name: str
    phone_number: str


class TransporterInfo(CommonBaseModel):
    company_name: str


class TruckInfo(CommonBaseModel):
    plate_number: str
