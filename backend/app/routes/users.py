from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import require_admin
from ..models import User
from ..schemas.auth import AdminUserUpdate, UserOut

router = APIRouter(prefix="/users", tags=["Users (Admin)"])


@router.get("", response_model=list[UserOut])
def list_users(
    q: str = Query(default=""),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List registered student and staff accounts for the admin Manage Users table."""
    stmt = select(User).order_by(User.id.asc())
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                User.name.ilike(pattern),
                User.member_code.ilike(pattern),
                User.email.ilike(pattern),
                User.department.ilike(pattern),
            )
        )
    return [UserOut.model_validate(u) for u in db.scalars(stmt).all()]


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Update a user's role or active/suspended status (admin only)."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin_user.id and payload.status == "Suspended":
        raise HTTPException(status_code=400, detail="You cannot suspend your own account.")

    if payload.role is not None:
        user.role = payload.role
    if payload.status is not None:
        user.status = payload.status

    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
