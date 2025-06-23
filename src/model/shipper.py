from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID
from uuid import uuid4

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.core.dt import now_utc
from src.model.base import Base


class Shipper(Base):
    __tablename__ = "shippers"

    id: Mapped[UUID] = mapped_column(PGUUID[UUID](as_uuid=True), primary_key=True, default=uuid4)
    first_name: Mapped[Optional[str]]
    last_name: Mapped[Optional[str]]
    email: Mapped[str]
    phone_number: Mapped[Optional[str]]
    company_name: Mapped[Optional[str]]
    company_phone_number: Mapped[Optional[str]]
    company_email: Mapped[Optional[str]]
    company_address: Mapped[Optional[str]]
    account_password: Mapped[str]
    is_verified: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=False)
    logged_out: Mapped[Optional[bool]]
    verification_docs_key: Mapped[Optional[str]]
    uploaded_verification_docs: Mapped[Optional[bool]]
    bd_id: Mapped[Optional[int]] = mapped_column(ForeignKey("business_developers.id"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]
