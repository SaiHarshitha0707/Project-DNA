from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Component(Base):
    """Electronic or mechanical lab component tracked in inventory."""

    __tablename__ = "components"
    __table_args__ = (
        CheckConstraint("total_quantity >= 0", name="ck_components_total_qty_nonneg"),
        CheckConstraint("available_quantity >= 0", name="ck_components_avail_qty_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    component_name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, default="")
    typical_project: Mapped[str] = mapped_column(String(160), default="")
    condition: Mapped[str] = mapped_column(String(40), default="Good")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    total_quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    available_quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="Central Lab · Shelf A")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
    )

    category: Mapped["Category"] = relationship(back_populates="components")
    borrow_requests: Mapped[list["BorrowRequest"]] = relationship(
        back_populates="component",
        cascade="all, delete-orphan",
    )
    usage_records: Mapped[list["UsageHistory"]] = relationship(
        back_populates="component",
        cascade="all, delete-orphan",
    )
