from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies.auth import get_current_user, require_admin
from ..models import BorrowRequest, Component, UsageHistory, User
from ..schemas.borrow import UsageHistoryOut
from ..utils.formatting import format_display_date

router = APIRouter(tags=["Usage History"])


def _to_history_out(record: UsageHistory) -> UsageHistoryOut:
    req = record.borrow_request
    return UsageHistoryOut(
        id=record.id,
        borrow_request_id=record.borrow_request_id,
        student_id=record.student_id,
        student_name=record.student.name if record.student else "Student",
        component_id=record.component_id,
        component_name=record.component.component_name if record.component else "Component",
        component_image=record.component.image_url if record.component else "",
        project=req.project if req else "Student project",
        borrowed_at=format_display_date(record.borrowed_at),
        returned_at=format_display_date(record.returned_at) if record.returned_at else None,
        status="Returned" if record.returned_at is not None else "Borrowed",
    )


def _filter_history(
    db: Session,
    student_id: int | None = None,
    component_id: int | None = None,
    q: str = "",
    status_filter: str = "all",
) -> list[UsageHistoryOut]:
    stmt = (
        select(UsageHistory)
        .join(UsageHistory.component)
        .join(UsageHistory.borrow_request)
        .options(
            joinedload(UsageHistory.component),
            joinedload(UsageHistory.student),
            joinedload(UsageHistory.borrow_request),
        )
        .order_by(UsageHistory.id.desc())
    )
    if student_id is not None:
        stmt = stmt.where(UsageHistory.student_id == student_id)
    if component_id is not None:
        stmt = stmt.where(UsageHistory.component_id == component_id)
    if status_filter == "Returned":
        stmt = stmt.where(UsageHistory.returned_at.is_not(None))
    elif status_filter == "Borrowed":
        stmt = stmt.where(UsageHistory.returned_at.is_(None))
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Component.component_name.ilike(pattern), BorrowRequest.project.ilike(pattern)))

    return [_to_history_out(r) for r in db.scalars(stmt).all()]


@router.get("/history/my", response_model=list[UsageHistoryOut])
def get_my_history(
    q: str = Query(default=""),
    status_filter: str = Query(default="all", alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the authenticated student's personal borrowing and return history."""
    return _filter_history(db, student_id=current_user.id, q=q, status_filter=status_filter)


@router.get("/history", response_model=list[UsageHistoryOut])
def get_all_history(
    q: str = Query(default=""),
    status_filter: str = Query(default="all", alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Return all component usage history across the lab (admin only)."""
    return _filter_history(db, q=q, status_filter=status_filter)


@router.get("/components/{component_id}/history", response_model=list[UsageHistoryOut])
def get_component_history(
    component_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return usage history for a specific component (shown on Component Details)."""
    if not db.get(Component, component_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")
    return _filter_history(db, component_id=component_id)
