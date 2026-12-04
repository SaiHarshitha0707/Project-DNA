from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UsageHistory(Base):
    """Permanent record of approved/borrowed components and when they were returned."""

    __tablename__ = "usage_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    component_id: Mapped[int] = mapped_column(
        ForeignKey("components.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    borrow_request_id: Mapped[int] = mapped_column(
        ForeignKey("borrow_requests.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    borrowed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    student: Mapped["User"] = relationship(back_populates="usage_records")
    component: Mapped["Component"] = relationship(back_populates="usage_records")
    borrow_request: Mapped["BorrowRequest"] = relationship(back_populates="usage_history")
