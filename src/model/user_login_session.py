from __future__ import annotations

# from src.constants import UserType
# from src.model.base import Base
# from sqlalchemy.orm import Mapped
# from sqlalchemy.orm import mapped_column
# from datetime import datetime
# from uuid import UUID
# from sqlalchemy import ForeignKey


# class UserLoginSession(Base):
#     __tablename__ = "user_login_sessions"

#     token_hash: Mapped[str] = mapped_column(primary_key=True)
#     token_expires_at: Mapped[datetime]
#     user_id: Mapped[UUID] = mapped_column(ForeignKey("shippers.id"))
#     user_type: Mapped[int]
#     started_at: Mapped[datetime]
