from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from ..models import BorrowRequest, Component, Notification, UsageHistory, User
from ..schemas.borrow import BorrowRequestCreate


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _load_request(db: Session, request_id: int) -> BorrowRequest:
    req = db.scalar(
        select(BorrowRequest)
        .options(joinedload(BorrowRequest.component), joinedload(BorrowRequest.student))
        .where(BorrowRequest.id == request_id)
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrow request not found.")
    return req


def submit_borrow_request(db: Session, student: User, payload: BorrowRequestCreate) -> BorrowRequest:
    """Create a Pending borrow request after verifying existence, stock, and duplicates."""
    component = db.get(Component, payload.component_id)
    if not component:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")

    if component.available_quantity < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {component.available_quantity} unit(s) of {component.component_name} available.",
        )

    duplicate = db.scalar(
        select(BorrowRequest).where(
            BorrowRequest.student_id == student.id,
            BorrowRequest.component_id == component.id,
            BorrowRequest.request_status == "Pending",
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already have a pending request (#{duplicate.id}) for {component.component_name}.",
        )

    due = payload.due_date or (_utcnow().date() + timedelta(days=7))
    req = BorrowRequest(
        student_id=student.id,
        component_id=component.id,
        quantity=payload.quantity,
        project=payload.project.strip(),
        purpose=payload.purpose.strip(),
        request_status="Pending",
        due_date=due,
    )
    db.add(req)
    db.add(
        Notification(
            user_id=student.id,
            title="Borrowing request submitted",
            detail=f"Your request for {component.component_name} (qty {payload.quantity}) is pending approval.",
        )
    )

    admins = db.scalars(select(User).where(User.role == "admin", User.status == "Active")).all()
    for admin in admins:
        db.add(
            Notification(
                user_id=admin.id,
                title="New borrowing request",
                detail=f"{student.name} requested {component.component_name} (qty {payload.quantity}).",
            )
        )

    db.commit()
    return _load_request(db, req.id)


def approve_borrow_request(db: Session, admin: User, request_id: int) -> BorrowRequest:
    """
    Atomically approve a Pending request inside a database transaction:
    - Prevents students from approving their own request.
    - Uses an atomic conditional UPDATE (available_quantity >= quantity) so
      two concurrent approvals cannot allocate the same stock.
    - Creates the corresponding UsageHistory record.
    """
    req = _load_request(db, request_id)
    if req.student_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot approve your own borrowing request.",
        )
    if req.request_status != "Pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only Pending requests can be approved (current status: {req.request_status}).",
        )

    # Atomic stock deduction guarded against concurrent approvals
    stmt = (
        update(Component)
        .where(
            Component.id == req.component_id,
            Component.available_quantity >= req.quantity,
        )
        .values(available_quantity=Component.available_quantity - req.quantity)
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Insufficient available quantity to approve this request.",
        )

    now = _utcnow()
    req.request_status = "Approved"
    req.approved_at = now
    req.admin_id = admin.id

    db.add(
        UsageHistory(
            student_id=req.student_id,
            component_id=req.component_id,
            borrow_request_id=req.id,
            borrowed_at=now,
        )
    )
    db.add(
        Notification(
            user_id=req.student_id,
            title="Borrowing request approved",
            detail=f"Your request for {req.component.component_name} (#{req.id}) was approved and is ready for pickup.",
        )
    )

    db.commit()
    return _load_request(db, req.id)


def reject_borrow_request(db: Session, admin: User, request_id: int) -> BorrowRequest:
    """Reject a Pending borrowing request without modifying component inventory."""
    req = _load_request(db, request_id)
    if req.request_status != "Pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only Pending requests can be rejected (current status: {req.request_status}).",
        )

    req.request_status = "Rejected"
    req.admin_id = admin.id

    db.add(
        Notification(
            user_id=req.student_id,
            title="Borrowing request rejected",
            detail=f"Your request for {req.component.component_name} (#{req.id}) was rejected by lab staff.",
        )
    )
    db.commit()
    return _load_request(db, req.id)


def issue_borrow_request(db: Session, admin: User, request_id: int) -> BorrowRequest:
    """Optional pickup handoff transition: Approved -> Issued (stock was already reserved on approval)."""
    req = _load_request(db, request_id)
    if req.request_status != "Approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Approved requests can be marked as Issued.",
        )
    req.request_status = "Issued"
    req.admin_id = admin.id
    db.add(
        Notification(
            user_id=req.student_id,
            title="Component issued",
            detail=f"{req.component.component_name} (#{req.id}) has been handed over to you.",
        )
    )
    db.commit()
    return _load_request(db, req.id)


def return_borrow_request(db: Session, admin: User, request_id: int) -> BorrowRequest:
    """
    Record component return atomically:
    - Prevents returning an already-returned or unapproved request.
    - Increments available_quantity safely (capped at total_quantity).
    - Stamps returned_at on both BorrowRequest and UsageHistory.
    """
    req = _load_request(db, request_id)
    if req.request_status == "Returned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This borrowing request has already been returned.",
        )
    if req.request_status not in {"Approved", "Issued"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot return a request in '{req.request_status}' status.",
        )

    # Atomic restore guarded by total_quantity
    comp = db.get(Component, req.component_id)
    if comp:
        new_avail = min(comp.total_quantity, comp.available_quantity + req.quantity)
        comp.available_quantity = new_avail

    now = _utcnow()
    req.request_status = "Returned"
    req.returned_at = now
    req.admin_id = admin.id

    history = db.scalar(select(UsageHistory).where(UsageHistory.borrow_request_id == req.id))
    if history:
        history.returned_at = now
    else:
        db.add(
            UsageHistory(
                student_id=req.student_id,
                component_id=req.component_id,
                borrow_request_id=req.id,
                borrowed_at=req.approved_at or req.requested_at,
                returned_at=now,
            )
        )

    db.add(
        Notification(
            user_id=req.student_id,
            title="Component returned",
            detail=f"Thank you for returning {req.component.component_name} (#{req.id}).",
        )
    )

    db.commit()
    return _load_request(db, req.id)


def cancel_borrow_request(db: Session, student: User, request_id: int) -> BorrowRequest:
    """Allow a student to cancel their own Pending request."""
    req = _load_request(db, request_id)
    if req.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only cancel your own requests.")
    if req.request_status != "Pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Pending requests can be cancelled.",
        )

    req.request_status = "Cancelled"
    db.commit()
    return _load_request(db, req.id)
