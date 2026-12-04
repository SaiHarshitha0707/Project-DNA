import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user
from ..models import Notification, User
from ..schemas.auth import (
    ForgotPasswordRequest,
    ProfileUpdate,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)
from ..utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _generate_student_code(db: Session, requested_code: str | None) -> str:
    if requested_code and requested_code.strip():
        code = requested_code.strip().upper()
        if db.scalar(select(User).where(User.member_code == code)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student ID is already registered.",
            )
        return code

    for _ in range(15):
        candidate = f"STU{secrets.randbelow(9000) + 1000}"
        if not db.scalar(select(User).where(User.member_code == candidate)):
            return candidate
    raise HTTPException(status_code=500, detail="Could not generate unique student ID.")


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: UserRegister, db: Session = Depends(get_db)):
    """Register a new student account and return a JWT access token."""
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        member_code=_generate_student_code(db, payload.member_code),
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role="student",
        department=payload.department.strip() or "General Engineering",
        year_of_study=payload.year_of_study,
        status="Active",
    )
    db.add(user)
    db.flush()

    db.add(
        Notification(
            user_id=user.id,
            title="Welcome to Project DNA",
            detail="Explore the component library and find parts for your next build.",
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role, user.email)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """Verify email/password credentials and return a signed JWT access token."""
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid college email or password.",
        )

    if user.status != "Active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is suspended. Contact lab staff.",
        )

    if payload.expected_role and user.role != payload.expected_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This account is registered as '{user.role}', not '{payload.expected_role}'.",
        )

    token = create_access_token(user.id, user.role, user.email)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update the authenticated user's profile fields."""
    if payload.email is not None:
        normalized_email = payload.email.strip().lower()
        conflict = db.scalar(
            select(User).where(User.email == normalized_email, User.id != current_user.id)
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That email is already used by another account.",
            )
        current_user.email = normalized_email

    if payload.name is not None:
        current_user.name = payload.name.strip()
    if payload.department is not None:
        current_user.department = payload.department.strip()
    if payload.year_of_study is not None and current_user.role == "student":
        current_user.year_of_study = payload.year_of_study.strip()

    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Notify active lab administrators when a user requests a password reset."""
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user:
        admins = db.scalars(select(User).where(User.role == "admin", User.status == "Active")).all()
        for admin in admins:
            db.add(
                Notification(
                    user_id=admin.id,
                    title="Password reset requested",
                    detail=f"{user.name} ({user.email}) requested a password reset.",
                )
            )
        db.commit()
    return {
        "message": "If an account exists for that email, lab staff have been notified to help reset your password."
    }
