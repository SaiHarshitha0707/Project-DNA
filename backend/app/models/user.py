from datetime import datetime, timezone
from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Registered student or lab administrator account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="student", index=True)
    department: Mapped[str] = mapped_column(String(120), default="General Engineering")
    year_of_study: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    borrow_requests: Mapped[list["BorrowRequest"]] = relationship(
        back_populates="student",
        foreign_keys="BorrowRequest.student_id",
        cascade="all, delete-orphan",
    )
    reviewed_requests: Mapped[list["BorrowRequest"]] = relationship(
        back_populates="admin",
        foreign_keys="BorrowRequest.admin_id",
    )
    usage_records: Mapped[list["UsageHistory"]] = relationship(
        back_populates="student",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
