from __future__ import annotations

import typing
from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.constants import TransporterStatus
from src.core.dt import now_utc
from src.model.base import Base
from src.model.truck import Truck

if typing.TYPE_CHECKING:
    from src.model.driver import Driver
    from src.model.shipment import Shipment


class Transporter(Base):
    __tablename__ = "transporters"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_name: Mapped[str]
    company_phone_number: Mapped[str]
    company_email: Mapped[str]
    company_address: Mapped[str]
    first_name: Mapped[str]
    last_name: Mapped[str]
    phone_number: Mapped[str]
    insurance_policy_number: Mapped[Optional[str]]
    status_id: Mapped[TransporterStatus] = mapped_column(Integer)
    verification_docs_key: Mapped[Optional[str]]
    uploaded_verification_docs: Mapped[Optional[bool]]

    account_password: Mapped[str]

    bd_id: Mapped[Optional[int]] = mapped_column(ForeignKey("business_developers.id"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    drivers: Mapped[list["Driver"]] = relationship(back_populates="transporter", uselist=True, lazy="selectin")
    trucks: Mapped[list["Truck"]] = relationship(back_populates="transporter", uselist=True, lazy="selectin")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="transporter", uselist=True, lazy="selectin")
