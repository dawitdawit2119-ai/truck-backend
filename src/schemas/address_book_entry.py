from src.schemas.common import CommonBaseModel
from uuid import UUID
from pydantic import EmailStr
from typing import Optional
from datetime import datetime


class AddressBookEntryBase(CommonBaseModel):
    country: str
    region: str
    name: str
    contact_name: str
    contact_phone_number: str
    contact_email: EmailStr
    address: str
    notes: Optional[str] = None


class AddressBookEntryCreate(AddressBookEntryBase):
    pass


class AddressBookEntryUpdate(AddressBookEntryBase):
    pass


class AddressBookEntryData(AddressBookEntryBase):
    id: int
    shipper_id: UUID

    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
