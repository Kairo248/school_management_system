from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.attendance import Attendance
from app.models.daily_register import DailyRegister
from app.models.enums import (
    AttendanceStatus,
    RegisterStatus,
    StudentStatus,
    UserRole,
    WalletOwnerType,
)
from app.models.homework_record import HomeworkRecord
from app.models.school_class import SchoolClass
from app.models.student import Student
from app.models.uniform_record import UniformRecord
from app.models.user import User
from app.schemas.registers import (
    DailyRegisterPublic,
    DailyRegisterSaveRequest,
    RegisterEntryPublic,
    WalletCreditSummary,
)
from app.services.wallet_earning import (
    REFERENCE_DAILY_REGISTER,
    calculate_daily_percent,
    credit_wallet,
    get_active_earning_rule,
    get_or_create_wallet,
)


def assert_can_access_class(user: User, school_class: SchoolClass) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.TEACHER and school_class.teacher_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this class",
    )


def get_class_or_404(db: Session, class_id: int) -> SchoolClass:
    school_class = db.get(SchoolClass, class_id)
    if school_class is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
    return school_class


def list_active_class_students(db: Session, class_id: int) -> list[Student]:
    return list(
        db.scalars(
            select(Student)
            .options(joinedload(Student.school_class))
            .where(
                Student.class_id == class_id,
                Student.status == StudentStatus.ACTIVE,
            )
            .order_by(Student.last_name, Student.first_name)
        ).unique().all()
    )


def load_register(
    db: Session, class_id: int, register_date: date
) -> DailyRegister | None:
    return db.scalar(
        select(DailyRegister)
        .options(
            joinedload(DailyRegister.attendance_records),
            joinedload(DailyRegister.uniform_records),
            joinedload(DailyRegister.homework_records),
        )
        .where(
            DailyRegister.class_id == class_id,
            DailyRegister.register_date == register_date,
        )
    )


def build_register_response(
    db: Session,
    register: DailyRegister | None,
    *,
    class_id: int,
    register_date: date,
    wallet_credits: list[WalletCreditSummary] | None = None,
    class_average_percent: Decimal | None = None,
) -> DailyRegisterPublic:
    students = list_active_class_students(db, class_id)
    attendance_map = {}
    uniform_map = {}
    homework_map = {}

    if register is not None:
        attendance_map = {a.student_id: a for a in register.attendance_records}
        uniform_map = {u.student_id: u for u in register.uniform_records}
        homework_map = {h.student_id: h for h in register.homework_records}

    entries: list[RegisterEntryPublic] = []
    for student in students:
        att = attendance_map.get(student.id)
        uni = uniform_map.get(student.id)
        hw = homework_map.get(student.id)
        entries.append(
            RegisterEntryPublic(
                student_id=student.id,
                student_number=student.student_number,
                first_name=student.first_name,
                last_name=student.last_name,
                attendance_status=att.status if att else None,
                is_full_uniform=uni.is_full_uniform if uni else None,
                missing_items=uni.missing_items if uni else None,
                uniform_notes=uni.notes if uni else None,
                homework_status=hw.status if hw else None,
                homework_remarks=hw.remarks if hw else None,
            )
        )

    if register is None:
        # Virtual empty draft (not persisted until first save)
        return DailyRegisterPublic(
            id=0,
            class_id=class_id,
            register_date=register_date,
            teacher_id=0,
            status=RegisterStatus.DRAFT,
            submitted_at=None,
            entries=entries,
            wallet_credits=None,
            class_average_percent=None,
        )

    return DailyRegisterPublic(
        id=register.id,
        class_id=register.class_id,
        register_date=register.register_date,
        teacher_id=register.teacher_id,
        status=register.status,
        submitted_at=register.submitted_at,
        entries=entries,
        wallet_credits=wallet_credits,
        class_average_percent=class_average_percent,
    )


def _validate_entries(
    *,
    students: list[Student],
    payload: DailyRegisterSaveRequest,
) -> dict[int, object]:
    student_ids = {s.id for s in students}
    payload_ids = [e.student_id for e in payload.entries]

    if len(payload_ids) != len(set(payload_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate student_id in entries",
        )

    missing = student_ids - set(payload_ids)
    extra = set(payload_ids) - student_ids
    if missing or extra:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Entries must include exactly the active students in this class",
                "missing_student_ids": sorted(missing),
                "unknown_student_ids": sorted(extra),
            },
        )

    entry_map = {e.student_id: e for e in payload.entries}
    for student_id, entry in entry_map.items():
        if entry.attendance_status == AttendanceStatus.ABSENT:
            continue
        if entry.is_full_uniform is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Student {student_id}: is_full_uniform is required when not absent",
            )
        if entry.is_full_uniform is False and not entry.missing_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Student {student_id}: missing_items is required "
                    "when is_full_uniform is false"
                ),
            )
        if entry.homework_status is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Student {student_id}: homework_status is required when not absent",
            )
    return entry_map


def save_daily_register(
    db: Session,
    *,
    school_class: SchoolClass,
    register_date: date,
    payload: DailyRegisterSaveRequest,
    current_user: User,
) -> DailyRegisterPublic:
    students = list_active_class_students(db, school_class.id)
    if not students:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Class has no active students",
        )

    entry_map = _validate_entries(students=students, payload=payload)
    existing = load_register(db, school_class.id, register_date)

    if existing is not None and existing.status == RegisterStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This register is already submitted and locked",
        )

    if existing is None:
        register = DailyRegister(
            class_id=school_class.id,
            register_date=register_date,
            teacher_id=current_user.id,
            status=RegisterStatus.DRAFT,
        )
        db.add(register)
        db.flush()
    else:
        register = existing
        register.teacher_id = current_user.id
        # Clear previous detail rows (draft overwrite)
        register.attendance_records.clear()
        register.uniform_records.clear()
        register.homework_records.clear()
        db.flush()

    for student in students:
        entry = entry_map[student.id]
        db.add(
            Attendance(
                daily_register_id=register.id,
                student_id=student.id,
                status=entry.attendance_status,
            )
        )

        if entry.attendance_status == AttendanceStatus.ABSENT:
            db.add(
                UniformRecord(
                    daily_register_id=register.id,
                    student_id=student.id,
                    is_full_uniform=None,
                    missing_items=None,
                    notes=None,
                )
            )
            db.add(
                HomeworkRecord(
                    daily_register_id=register.id,
                    student_id=student.id,
                    status=None,
                    remarks=None,
                )
            )
        else:
            db.add(
                UniformRecord(
                    daily_register_id=register.id,
                    student_id=student.id,
                    is_full_uniform=entry.is_full_uniform,
                    missing_items=entry.missing_items,
                    notes=entry.uniform_notes,
                )
            )
            db.add(
                HomeworkRecord(
                    daily_register_id=register.id,
                    student_id=student.id,
                    status=entry.homework_status,
                    remarks=entry.homework_remarks,
                )
            )

    wallet_credits: list[WalletCreditSummary] | None = None
    class_average: Decimal | None = None

    if payload.status == RegisterStatus.SUBMITTED:
        register.status = RegisterStatus.SUBMITTED
        register.submitted_at = datetime.now(UTC)
        wallet_credits, class_average = _apply_wallet_credits(
            db,
            register=register,
            students=students,
            entry_map=entry_map,
            school_class=school_class,
            created_by=current_user.id,
        )
    else:
        register.status = RegisterStatus.DRAFT
        register.submitted_at = None

    db.commit()
    db.refresh(register)
    register = load_register(db, school_class.id, register_date)
    assert register is not None

    return build_register_response(
        db,
        register,
        class_id=school_class.id,
        register_date=register_date,
        wallet_credits=wallet_credits,
        class_average_percent=class_average,
    )


def _apply_wallet_credits(
    db: Session,
    *,
    register: DailyRegister,
    students: list[Student],
    entry_map: dict,
    school_class: SchoolClass,
    created_by: int,
) -> tuple[list[WalletCreditSummary], Decimal]:
    """
    Credit wallets from a submitted register when earning rules exist.

    If no active rules are configured (or class has no teacher), skip wallet
    population and still allow the register submit to succeed.
    """
    rule = get_active_earning_rule(db)
    if rule is None:
        return [], Decimal("0")

    credits: list[WalletCreditSummary] = []
    percents: list[Decimal] = []

    for student in students:
        entry = entry_map[student.id]
        daily_percent = calculate_daily_percent(
            attendance_status=entry.attendance_status,
            is_full_uniform=entry.is_full_uniform,
            homework_status=entry.homework_status,
            rule=rule,
        )
        percents.append(daily_percent)
        points = int(
            (daily_percent / Decimal("100") * Decimal(rule.student_points_per_100)).quantize(
                Decimal("1")
            )
        )

        wallet = get_or_create_wallet(
            db,
            owner_type=WalletOwnerType.STUDENT,
            owner_id=student.id,
        )
        credit_wallet(
            db,
            wallet=wallet,
            amount=points,
            reason=f"Daily register {register.register_date.isoformat()} performance",
            reference_type=REFERENCE_DAILY_REGISTER,
            reference_id=register.id,
            created_by=created_by,
        )
        credits.append(
            WalletCreditSummary(
                student_id=student.id,
                owner_type=WalletOwnerType.STUDENT.value,
                points=points,
                daily_percent=daily_percent,
            )
        )

    class_average = (
        (sum(percents) / Decimal(len(percents))).quantize(Decimal("0.01"))
        if percents
        else Decimal("0")
    )

    if school_class.teacher_id is None:
        return credits, class_average

    teacher_points = int(
        (class_average / Decimal("100") * Decimal(rule.teacher_points_per_100)).quantize(
            Decimal("1")
        )
    )
    teacher_wallet = get_or_create_wallet(
        db,
        owner_type=WalletOwnerType.TEACHER,
        owner_id=school_class.teacher_id,
    )
    credit_wallet(
        db,
        wallet=teacher_wallet,
        amount=teacher_points,
        reason=f"Class average for register {register.register_date.isoformat()}",
        reference_type=REFERENCE_DAILY_REGISTER,
        reference_id=register.id,
        created_by=created_by,
    )
    credits.append(
        WalletCreditSummary(
            student_id=None,
            owner_type=WalletOwnerType.TEACHER.value,
            points=teacher_points,
            daily_percent=class_average,
        )
    )

    return credits, class_average
