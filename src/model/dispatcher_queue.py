from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.core.dt import now_utc
from src.model.base import Base
from src.model.transporter import Transporter


class DispatcherQueue(Base):
    __tablename__ = "dispatcher_queue"

    transporter_id: Mapped[int] = mapped_column(ForeignKey("transporters.id"), primary_key=True)
    last_dispatched_at: Mapped[datetime]

    created_at: Mapped[datetime] = mapped_column(default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(default=now_utc, onupdate=now_utc)
    created_by: Mapped[int]
    updated_by: Mapped[int]

    transporter: Mapped["Transporter"] = relationship(lazy="selectin")
