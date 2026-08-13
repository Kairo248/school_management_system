from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.enums import UserRole
from app.models.school_class import SchoolClass
from app.models.user import User
from app.schemas.classes import ClassCreate, ClassPublic, ClassUpdate

router = APIRouter(prefix="/classes", tags=["classes"])


def _get_class_or_404(db: Session, class_id: int) -> SchoolClass:
    school_class = db.scalar(
        select(SchoolClass)
        .options(joinedload(SchoolClass.teacher))
        .where(SchoolClass.id == class_id)
    )
    if school_class is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
    return school_class


def _validate_teacher_assignment(db: Session, teacher_id: int | None) -> None:
    """Teacher must exist, be role=teacher, and be active."""
    if teacher_id is None:
        return

    teacher = db.get(User, teacher_id)
    if teacher is None or teacher.role != UserRole.TEACHER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="teacher_id must belong to an active teacher account",
        )
    if not teacher.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign an inactive teacher to a class",
        )


@router.post("", response_model=ClassPublic, status_code=status.HTTP_201_CREATED)
def create_class(
    payload: ClassCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ClassPublic:
    _validate_teacher_assignment(db, payload.teacher_id)

    school_class = SchoolClass(
        grade=payload.grade,
        class_name=payload.class_name.strip(),
        teacher_id=payload.teacher_id,
        is_active=True,
    )
    db.add(school_class)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A class with this grade and class_name already exists",
        ) from None

    return ClassPublic.model_validate(_get_class_or_404(db, school_class.id))


@router.get("", response_model=list[ClassPublic])
def list_classes(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    active_only: bool = False,
) -> list[ClassPublic]:
    stmt = (
        select(SchoolClass)
        .options(joinedload(SchoolClass.teacher))
        .order_by(SchoolClass.grade, SchoolClass.class_name)
    )
    if active_only:
        stmt = stmt.where(SchoolClass.is_active.is_(True))

    classes = db.scalars(stmt).unique().all()
    return [ClassPublic.model_validate(item) for item in classes]


@router.get("/{class_id}", response_model=ClassPublic)
def get_class(
    class_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ClassPublic:
    return ClassPublic.model_validate(_get_class_or_404(db, class_id))


@router.put("/{class_id}", response_model=ClassPublic)
def update_class(
    class_id: int,
    payload: ClassUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ClassPublic:
    school_class = _get_class_or_404(db, class_id)

    if payload.grade is not None:
        school_class.grade = payload.grade
    if payload.class_name is not None:
        school_class.class_name = payload.class_name.strip()
    if payload.is_active is not None:
        school_class.is_active = payload.is_active

    if payload.clear_teacher:
        school_class.teacher_id = None
    elif payload.teacher_id is not None:
        _validate_teacher_assignment(db, payload.teacher_id)
        school_class.teacher_id = payload.teacher_id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A class with this grade and class_name already exists",
        ) from None

    return ClassPublic.model_validate(_get_class_or_404(db, school_class.id))
