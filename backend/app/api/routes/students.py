from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.enums import StudentStatus, UserRole, WalletOwnerType
from app.models.school_class import SchoolClass
from app.models.student import Student
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.students import (
    OcrExtractResult,
    StudentCreate,
    StudentImportResult,
    StudentImportRowsRequest,
    StudentPublic,
    StudentUpdate,
)
from app.services.ocr_extract import OcrExtractError, extract_students_from_scan
from app.services.student_import import (
    StudentImportError,
    build_student_import_template,
    import_students_from_csv,
    import_students_from_row_dicts,
)

router = APIRouter(prefix="/students", tags=["students"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB


def _get_student_or_404(db: Session, student_id: int) -> Student:
    student = db.scalar(
        select(Student)
        .options(joinedload(Student.school_class))
        .where(Student.id == student_id)
    )
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    return student


def _get_active_class_or_400(db: Session, class_id: int) -> SchoolClass:
    school_class = db.get(SchoolClass, class_id)
    if school_class is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Class not found")
    if not school_class.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign student to an inactive class",
        )
    return school_class


def _ensure_unique_student_number(
    db: Session, student_number: str, exclude_id: int | None = None
) -> None:
    stmt = select(Student).where(Student.student_number == student_number)
    if exclude_id is not None:
        stmt = stmt.where(Student.id != exclude_id)
    existing = db.scalar(stmt)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this student_number already exists",
        )


@router.get("/import/template")
def download_import_template(
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Response:
    """
    Download the official CSV template for bulk student registration.

    Staff can open this in Excel, fill rows, then Save As CSV UTF-8.
    """
    content = build_student_import_template()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="student_import_template.csv"'
        },
    )


@router.post("/import-rows", response_model=StudentImportResult)
def import_students_rows(
    payload: StudentImportRowsRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StudentImportResult:
    """
    Version 2 import: frontend converts Excel/CSV to rows, API validates and saves.

    This keeps spreadsheet parsing out of the API process.
    """
    try:
        imported_count = import_students_from_row_dicts(db, payload.rows)
    except StudentImportError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Import failed. No students were saved.",
                "errors": [e.model_dump() for e in exc.errors],
            },
        ) from None
    except Exception:
        db.rollback()
        raise

    return StudentImportResult(
        imported_count=imported_count,
        message="Import successful",
    )


@router.post("/ocr/extract", response_model=OcrExtractResult)
async def extract_students_from_ocr(
    file: UploadFile = File(...),
    form_mode: str = Form("single"),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> OcrExtractResult:
    """
    Path 2 — accept a scanned intake form and return draft student row(s).

    form_mode:
    - single → one-student form (FORMS + QUERIES)
    - group → multi-student CSV-style sheet (TABLES)
    """
    data = await file.read()
    try:
        return extract_students_from_scan(
            filename=file.filename or "scan",
            content_type=file.content_type,
            data=data,
            form_mode=form_mode,
        )
    except OcrExtractError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.message,
        ) from None


@router.post("/import", response_model=StudentImportResult)
async def import_students(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StudentImportResult:
    """
    Upload a filled CSV template and import students.

    Strategy: all-or-nothing.
    If any row is invalid, nothing is saved.
    """
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported. Open the template in Excel, then Save As CSV UTF-8.",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 2MB",
        )

    try:
        imported_count = import_students_from_csv(db, file_bytes)
    except StudentImportError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Import failed. No students were saved.",
                "errors": [e.model_dump() for e in exc.errors],
            },
        ) from None
    except Exception:
        db.rollback()
        raise

    return StudentImportResult(
        imported_count=imported_count,
        message="Import successful",
    )


@router.post("", response_model=StudentPublic, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StudentPublic:
    _get_active_class_or_400(db, payload.class_id)
    student_number = payload.student_number.strip()
    _ensure_unique_student_number(db, student_number)

    student = Student(
        student_number=student_number,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        class_id=payload.class_id,
        guardian_name=payload.guardian_name.strip(),
        guardian_phone=payload.guardian_phone.strip(),
        consent_status=payload.consent_status,
        status=StudentStatus.ACTIVE,
    )
    db.add(student)
    db.flush()
    db.add(
        Wallet(
            owner_type=WalletOwnerType.STUDENT,
            owner_id=student.id,
            balance=0,
            is_active=True,
        )
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this student_number already exists",
        ) from None

    return StudentPublic.model_validate(_get_student_or_404(db, student.id))


@router.get("", response_model=list[StudentPublic])
def list_students(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    class_id: int | None = None,
    active_only: bool = False,
) -> list[StudentPublic]:
    stmt = (
        select(Student)
        .options(joinedload(Student.school_class))
        .order_by(Student.last_name, Student.first_name)
    )
    if class_id is not None:
        stmt = stmt.where(Student.class_id == class_id)
    if active_only:
        stmt = stmt.where(Student.status == StudentStatus.ACTIVE)

    students = db.scalars(stmt).unique().all()
    return [StudentPublic.model_validate(s) for s in students]


@router.get("/{student_id}", response_model=StudentPublic)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StudentPublic:
    return StudentPublic.model_validate(_get_student_or_404(db, student_id))


@router.put("/{student_id}", response_model=StudentPublic)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StudentPublic:
    student = _get_student_or_404(db, student_id)

    if payload.class_id is not None:
        _get_active_class_or_400(db, payload.class_id)
        student.class_id = payload.class_id

    if payload.student_number is not None:
        new_number = payload.student_number.strip()
        _ensure_unique_student_number(db, new_number, exclude_id=student.id)
        student.student_number = new_number

    if payload.first_name is not None:
        student.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        student.last_name = payload.last_name.strip()
    if payload.date_of_birth is not None:
        student.date_of_birth = payload.date_of_birth
    if payload.gender is not None:
        student.gender = payload.gender
    if payload.guardian_name is not None:
        student.guardian_name = payload.guardian_name.strip()
    if payload.guardian_phone is not None:
        student.guardian_phone = payload.guardian_phone.strip()
    if payload.consent_status is not None:
        student.consent_status = payload.consent_status
    if payload.status is not None:
        student.status = payload.status

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this student_number already exists",
        ) from None

    return StudentPublic.model_validate(_get_student_or_404(db, student.id))
