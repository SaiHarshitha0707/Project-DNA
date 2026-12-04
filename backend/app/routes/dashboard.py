from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, require_admin
from ..models import BorrowRequest, Component, User
from ..schemas.borrow import AdminDashboardOut

router = APIRouter(tags=["Dashboard"])


def _compute_dashboard(db: Session, student_id: int | None = None) -> AdminDashboardOut:
    component_types = db.scalar(select(func.count(Component.id))) or 0
    total_units = db.scalar(select(func.coalesce(func.sum(Component.total_quantity), 0))) or 0
    available_units = db.scalar(select(func.coalesce(func.sum(Component.available_quantity), 0))) or 0

    req_query = select(BorrowRequest.request_status, func.count(BorrowRequest.id))
    if student_id is not None:
        req_query = req_query.where(BorrowRequest.student_id == student_id)
    req_query = req_query.group_by(BorrowRequest.request_status)
    counts = dict(db.execute(req_query).all())

    active_proj_query = select(func.count(func.distinct(BorrowRequest.project))).where(
        BorrowRequest.request_status.in_(["Approved", "Issued"])
    )
    if student_id is not None:
        active_proj_query = active_proj_query.where(BorrowRequest.student_id == student_id)
    active_projects = db.scalar(active_proj_query) or 0

    return AdminDashboardOut(
        component_types=component_types,
        total_units=total_units,
        available_units=available_units,
        total_requests=sum(counts.values()),
        pending_requests=counts.get("Pending", 0),
        approved_requests=counts.get("Approved", 0),
        issued_requests=counts.get("Issued", 0),
        returned_requests=counts.get("Returned", 0),
        active_projects=active_projects,
    )


@router.get("/admin/dashboard", response_model=AdminDashboardOut)
def get_admin_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Aggregate lab inventory and request statistics for administrators."""
    return _compute_dashboard(db)


@router.get("/student/dashboard", response_model=AdminDashboardOut)
def get_student_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Aggregate inventory and personal borrowing statistics for the student dashboard."""
    return _compute_dashboard(db, student_id=current_user.id)
