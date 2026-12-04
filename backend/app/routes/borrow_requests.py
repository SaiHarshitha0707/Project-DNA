from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies.auth import get_current_user, require_admin
from ..models import BorrowRequest, User
from ..schemas.borrow import BorrowRequestCreate, BorrowRequestOut
from ..services.borrow_service import (
    approve_borrow_request,
    cancel_borrow_request,
    issue_borrow_request,
    reject_borrow_request,
    return_borrow_request,
    submit_borrow_request,
)
from ..utils.formatting import format_display_date

router = APIRouter(prefix="/borrow-requests", tags=["Borrow Requests"])


def _to_out(req: BorrowRequest) -> BorrowRequestOut:
    return BorrowRequestOut(
        id=req.id,
        student_id=req.student_id,
        student_name=req.student.name if req.student else "Student",
        student_code=req.student.member_code if req.student else "",
        component_id=req.component_id,
        component_name=req.component.component_name if req.component else "Component",
        component_image=req.component.image_url if req.component else "",
        quantity=req.quantity,
        project=req.project,
        purpose=req.purpose,
        request_status=req.request_status,
        requested_at=format_display_date(req.requested_at),
        due_date=format_display_date(req.due_date),
        approved_at=format_display_date(req.approved_at) if req.approved_at else None,
        returned_at=format_display_date(req.returned_at) if req.returned_at else None,
    )


@router.post("", response_model=BorrowRequestOut, status_code=status.HTTP_201_CREATED)
def create_borrow_request(
    payload: BorrowRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit a new component borrowing request."""
    req = submit_borrow_request(db, current_user, payload)
    return _to_out(req)


@router.get("/my", response_model=list[BorrowRequestOut])
def list_my_borrow_requests(
    status_filter: str = Query(default="all", alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the authenticated student's own borrowing requests."""
    stmt = (
        select(BorrowRequest)
        .options(joinedload(BorrowRequest.component), joinedload(BorrowRequest.student))
        .where(BorrowRequest.student_id == current_user.id)
        .order_by(BorrowRequest.id.desc())
    )
    if status_filter and status_filter != "all":
        stmt = stmt.where(BorrowRequest.request_status == status_filter)
    return [_to_out(r) for r in db.scalars(stmt).all()]


@router.get("", response_model=list[BorrowRequestOut])
def list_all_borrow_requests(
    status_filter: str = Query(default="all", alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List all student borrowing requests for admin review."""
    stmt = (
        select(BorrowRequest)
        .options(joinedload(BorrowRequest.component), joinedload(BorrowRequest.student))
        .order_by(BorrowRequest.id.desc())
    )
    if status_filter and status_filter != "all":
        stmt = stmt.where(BorrowRequest.request_status == status_filter)
    return [_to_out(r) for r in db.scalars(stmt).all()]


@router.put("/{request_id}/approve", response_model=BorrowRequestOut)
def approve_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Approve a pending request and atomically decrement available quantity."""
    return _to_out(approve_borrow_request(db, admin_user, request_id))


@router.put("/{request_id}/reject", response_model=BorrowRequestOut)
def reject_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Reject a pending request."""
    return _to_out(reject_borrow_request(db, admin_user, request_id))


@router.put("/{request_id}/issue", response_model=BorrowRequestOut)
def issue_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Mark an approved request as physically picked up / issued."""
    return _to_out(issue_borrow_request(db, admin_user, request_id))


@router.put("/{request_id}/return", response_model=BorrowRequestOut)
def return_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Record component return and restore available quantity."""
    return _to_out(return_borrow_request(db, admin_user, request_id))


@router.put("/{request_id}/cancel", response_model=BorrowRequestOut)
def cancel_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Allow a student to cancel their own Pending request."""
    return _to_out(cancel_borrow_request(db, current_user, request_id))
