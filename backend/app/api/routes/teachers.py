from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.school_class import SchoolClass
from app.models.user import User
from app.schemas.classes import ClassPublic
from app.schemas.teachers import (
    TeacherCreate,
    TeacherPasswordReset,
    TeacherPublic,
    TeacherUpdate,
)

router = APIRouter(prefix="/teachers", tags=["teachers"])


@router.get("/me/classes", response_model=list[ClassPublic])
def list_my_classes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ClassPublic]:
    """
    Classes visible to the logged-in user.

    - Teacher: only assigned classes
    - Admin: all active classes (oversight)
    """
    stmt = (
        select(SchoolClass)
        .options(joinedload(SchoolClass.teacher))
        .where(SchoolClass.is_active.is_(True))
        .order_by(SchoolClass.grade, SchoolClass.class_name)
    )
    if current_user.role == UserRole.TEACHER:
        stmt = stmt.where(SchoolClass.teacher_id == current_user.id)
    elif current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action",
        )

    classes = db.scalars(stmt).unique().all()
    return [ClassPublic.model_validate(item) for item in classes]


def _get_teacher_or_404(db: Session, teacher_id: int) -> User:
    teacher = db.get(User, teacher_id)
    if teacher is None or teacher.role != UserRole.TEACHER:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")
    return teacher


@router.post("", response_model=TeacherPublic, status_code=status.HTTP_201_CREATED)
def create_teacher(
    payload: TeacherCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TeacherPublic:
    """
    Create a teacher user.

    Security: role is forced to teacher — request cannot escalate to admin.
    """
    email = payload.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    teacher = User(
        email=email,
        password_hash=hash_password(payload.password),
        role=UserRole.TEACHER,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        is_active=True,
    )
    db.add(teacher)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        ) from None

    db.refresh(teacher)
    return TeacherPublic.model_validate(teacher)


@router.get("", response_model=list[TeacherPublic])
def list_teachers(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    active_only: bool = False,
) -> list[TeacherPublic]:
    """List teachers. Use ?active_only=true to hide deactivated accounts."""
    stmt = select(User).where(User.role == UserRole.TEACHER).order_by(User.last_name, User.first_name)
    if active_only:
        stmt = stmt.where(User.is_active.is_(True))

    teachers = db.scalars(stmt).all()
    return [TeacherPublic.model_validate(t) for t in teachers]


@router.get("/{teacher_id}", response_model=TeacherPublic)
def get_teacher(
    teacher_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TeacherPublic:
    teacher = _get_teacher_or_404(db, teacher_id)
    return TeacherPublic.model_validate(teacher)


@router.put("/{teacher_id}", response_model=TeacherPublic)
def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TeacherPublic:
    teacher = _get_teacher_or_404(db, teacher_id)

    if payload.email is not None:
        new_email = payload.email.lower()
        conflict = db.scalar(
            select(User).where(User.email == new_email, User.id != teacher.id)
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )
        teacher.email = new_email

    if payload.first_name is not None:
        teacher.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        teacher.last_name = payload.last_name.strip()
    if payload.is_active is not None:
        teacher.is_active = payload.is_active

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        ) from None

    db.refresh(teacher)
    return TeacherPublic.model_validate(teacher)


@router.post("/{teacher_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_teacher_password(
    teacher_id: int,
    payload: TeacherPasswordReset,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> None:
    """Admin sets a new password. Never returns the password."""
    teacher = _get_teacher_or_404(db, teacher_id)
    teacher.password_hash = hash_password(payload.new_password)
    db.commit()
