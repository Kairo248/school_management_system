"""
Seed a first admin user for local development.

Run from the backend folder:

    .\\.venv\\Scripts\\python -m scripts.seed_admin

Default credentials (change in production):
    email:    admin@school.test
    password: Admin123!
"""

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User

# Use a normal domain — email-validator rejects reserved TLDs like .test
DEFAULT_EMAIL = "admin@example.com"
DEFAULT_PASSWORD = "Admin123!"


def seed_admin() -> None:
    db = SessionLocal()
    try:
        existing = db.scalar(select(User).where(User.email == DEFAULT_EMAIL))
        if existing:
            print(f"Admin already exists: {DEFAULT_EMAIL}")
            return

        admin = User(
            email=DEFAULT_EMAIL,
            password_hash=hash_password(DEFAULT_PASSWORD),
            role=UserRole.ADMIN,
            first_name="System",
            last_name="Admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print("Admin created successfully")
        print(f"  email:    {DEFAULT_EMAIL}")
        print(f"  password: {DEFAULT_PASSWORD}")
        print("Change this password before any real deployment.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_admin()
