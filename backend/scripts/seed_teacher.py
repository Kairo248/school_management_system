"""
Seed a demo teacher for local daily-register testing.

Run from the backend folder:

    .\\.venv\\Scripts\\python -m scripts.seed_teacher

Ensures teacher@example.com exists and is assigned to at least one active class.
"""

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.school_class import SchoolClass
from app.models.user import User

DEFAULT_EMAIL = "teacher@example.com"
DEFAULT_PASSWORD = "Teacher123!"


def seed_teacher() -> None:
    db = SessionLocal()
    try:
        teacher = db.scalar(select(User).where(User.email == DEFAULT_EMAIL))
        if teacher is None:
            teacher = User(
                email=DEFAULT_EMAIL,
                password_hash=hash_password(DEFAULT_PASSWORD),
                role=UserRole.TEACHER,
                first_name="Demo",
                last_name="Teacher",
                is_active=True,
            )
            db.add(teacher)
            db.flush()
            print("Teacher created successfully")
        else:
            print(f"Teacher already exists: {DEFAULT_EMAIL}")

        assigned = db.scalar(
            select(SchoolClass).where(
                SchoolClass.is_active.is_(True),
                SchoolClass.teacher_id == teacher.id,
            )
        )
        if assigned is not None:
            print(
                f"Teacher already has class Grade {assigned.grade}{assigned.class_name} "
                f"(id={assigned.id})."
            )
        else:
            # Prefer an unassigned class; otherwise take the first active class for local demo.
            target = db.scalar(
                select(SchoolClass)
                .where(
                    SchoolClass.is_active.is_(True),
                    SchoolClass.teacher_id.is_(None),
                )
                .order_by(SchoolClass.grade, SchoolClass.class_name)
            )
            if target is None:
                target = db.scalar(
                    select(SchoolClass)
                    .where(SchoolClass.is_active.is_(True))
                    .order_by(SchoolClass.grade, SchoolClass.class_name)
                )
            if target is None:
                target = SchoolClass(
                    grade=8,
                    class_name="E",
                    teacher_id=teacher.id,
                    is_active=True,
                )
                db.add(target)
                db.flush()
                print(f"Created class Grade {target.grade}{target.class_name} for demo teacher.")
            else:
                previous = target.teacher_id
                target.teacher_id = teacher.id
                print(
                    f"Assigned class Grade {target.grade}{target.class_name} "
                    f"(id={target.id}) to demo teacher."
                    + (f" Previous teacher_id was {previous}." if previous else "")
                )

        db.commit()
        print(f"  email:    {DEFAULT_EMAIL}")
        print(f"  password: {DEFAULT_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_teacher()
