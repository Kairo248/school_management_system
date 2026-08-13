from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.enums import RegisterStatus
from app.models.user import User
from app.schemas.registers import (
    DailyRegisterListItem,
    DailyRegisterPublic,
    DailyRegisterSaveRequest,
    DailyRegisterSummary,
    RegisterOcrExtractResult,
)
from app.schemas.students import StudentPublic
from app.services.daily_register import (
    assert_can_access_class,
    build_register_response,
    get_class_or_404,
    list_active_class_students,
    load_register,
    save_daily_register,
)
from app.services.ocr_extract import OcrExtractError
from app.services.register_ocr import extract_register_marks_from_scan
from app.services.register_ops import build_register_summary, list_class_registers
from app.services.wallet_earning import get_active_earning_rule

router = APIRouter(prefix="/classes", tags=["daily-registers"])


@router.get("/{class_id}/students", response_model=list[StudentPublic])
def list_class_students(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[StudentPublic]:
    """Admin or assigned teacher can list students for register prep."""
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)
    students = list_active_class_students(db, class_id)
    return [StudentPublic.model_validate(s) for s in students]


@router.get("/{class_id}/daily-registers", response_model=list[DailyRegisterListItem])
def list_daily_registers(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    register_status: RegisterStatus | None = Query(default=None, alias="status"),
) -> list[DailyRegisterListItem]:
    """Register history for a class (newest first)."""
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)
    return list_class_registers(
        db,
        class_id=class_id,
        date_from=date_from,
        date_to=date_to,
        register_status=register_status,
    )


@router.get(
    "/{class_id}/daily-registers/{register_date}/summary",
    response_model=DailyRegisterSummary,
)
def get_daily_register_summary(
    class_id: int,
    register_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DailyRegisterSummary:
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)
    return build_register_summary(db, class_id=class_id, register_date=register_date)


@router.get("/{class_id}/daily-registers/{register_date}", response_model=DailyRegisterPublic)
def get_daily_register(
    class_id: int,
    register_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DailyRegisterPublic:
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)

    register = load_register(db, class_id, register_date)
    return build_register_response(
        db,
        register,
        class_id=class_id,
        register_date=register_date,
    )


@router.post(
    "/{class_id}/daily-registers/{register_date}/ocr/extract",
    response_model=RegisterOcrExtractResult,
)
async def extract_daily_register_ocr(
    class_id: int,
    register_date: date,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RegisterOcrExtractResult:
    """
    OCR a scanned paper mark sheet into draft marks for this class/date.

    Does not save. Teacher reviews in the UI, then PUT draft/submit as usual.
    """
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)

    existing = load_register(db, class_id, register_date)
    if existing is not None and existing.status == RegisterStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This register is already submitted and locked",
        )

    data = await file.read()
    try:
        return extract_register_marks_from_scan(
            db,
            class_id=class_id,
            filename=file.filename or "register-scan",
            content_type=file.content_type,
            data=data,
        )
    except OcrExtractError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.message,
        ) from None


@router.put("/{class_id}/daily-registers/{register_date}", response_model=DailyRegisterPublic)
def upsert_daily_register(
    class_id: int,
    register_date: date,
    payload: DailyRegisterSaveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DailyRegisterPublic:
    """
    Save draft or submit the daily register.

    On submit: locks register and credits student + teacher wallets.
    """
    school_class = get_class_or_404(db, class_id)
    assert_can_access_class(current_user, school_class)

    if payload.status == RegisterStatus.SUBMITTED:
        try:
            get_active_earning_rule(db)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from None

    try:
        return save_daily_register(
            db,
            school_class=school_class,
            register_date=register_date,
            payload=payload,
            current_user=current_user,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
