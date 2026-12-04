from datetime import date, datetime, timezone
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BorrowRequest(Base):
    """Student borrowing request and its approval/return lifecycle."""

    __tablename__ = "borrow_requests"
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_borrow_requests_qty_positive"),
    )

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
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    project: Mapped[str] = mapped_column(String(160), default="Student project")
    purpose: Mapped[str] = mapped_column(String(255), default="Project development")
    request_status: Mapped[str] = mapped_column(String(20), default="Pending", index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    student: Mapped["User"] = relationship(
        back_populates="borrow_requests",
        foreign_keys=[student_id],
    )
    admin: Mapped["User | None"] = relationship(
        back_populates="reviewed_requests",
        foreign_keys=[admin_id],
    )
    component: Mapped["Component"] = relationship(back_populates="borrow_requests")
    usage_history: Mapped["UsageHistory | None"] = relationship(
        back_populates="borrow_request",
        uselist=False,
        cascade="all, delete-orphan",
    )
