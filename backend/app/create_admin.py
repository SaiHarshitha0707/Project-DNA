"""
Dedicated CLI setup script to create the initial Project DNA admin account securely.

Usage (from backend/):
    python -m app.create_admin
"""
import getpass
import secrets
from sqlalchemy import select

from .database import Base, get_engine, get_session_local
from .models import User
from .utils.security import hash_password


def main() -> None:
    Base.metadata.create_all(bind=get_engine())
    name = input("Admin full name [Lab Staff]: ").strip() or "Lab Staff"
    email = input("Admin college email: ").strip().lower()
    if not email:
        raise SystemExit("Error: email is required.")

    password = getpass.getpass("Admin password (min 6 chars): ")
    if len(password) < 6:
        raise SystemExit("Error: password must be at least 6 characters.")

    session_factory = get_session_local()
    with session_factory() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            existing.role = "admin"
            existing.password_hash = hash_password(password)
            existing.name = name
            existing.status = "Active"
            db.commit()
            print(f"Updated existing account '{email}' with admin privileges.")
            return

        code = f"LAB{secrets.randbelow(900) + 100}"
        while db.scalar(select(User).where(User.member_code == code)):
            code = f"LAB{secrets.randbelow(900) + 100}"

        admin = User(
            member_code=code,
            name=name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            department="Central Lab",
            year_of_study=None,
            status="Active",
        )
        db.add(admin)
        db.commit()
        print(f"Created initial admin account '{email}' (ID: {code}).")


if __name__ == "__main__":
    main()
