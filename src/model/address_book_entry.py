# src/models/facility_address.py
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base
from uuid import UUID


class AddressBookEntry(Base):
    __tablename__ = "address_book_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shipper_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("shippers.id"), nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    contact_name: Mapped[str] = mapped_column(nullable=False)
    contact_phone_number: Mapped[str] = mapped_column(nullable=False)
    contact_email: Mapped[str] = mapped_column(nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(nullable=True)
    country: Mapped[str] = mapped_column(nullable=False)
    region: Mapped[str] = mapped_column(nullable=False)
    address: Mapped[str] = mapped_column(nullable=False)
    is_deleted: Mapped[bool]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
