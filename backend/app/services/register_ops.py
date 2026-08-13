from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.daily_register import DailyRegister
from app.models.enums import (
    AttendanceStatus,
    HomeworkStatus,
    RegisterStatus,
    StudentStatus,
    UserRole,
    WalletOwnerType,
    WalletTxType,
)
from app.models.school_class import SchoolClass
from app.models.student import Student
from app.models.user import User
from app.models.wallet import Wallet, WalletTransaction
from app.schemas.registers import (
    DailyRegisterListItem,
    DailyRegisterSummary,
    StudentEarningPublic,
    WalletTransactionPublic,
)
from app.services.daily_register import assert_can_access_class, get_class_or_404, load_register
from app.services.wallet_earning import calculate_daily_percent, get_active_earning_rule


def list_class_registers(
    db: Session,
    *,
    class_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
    register_status: RegisterStatus | None = None,
) -> list[DailyRegisterListItem]:
    stmt = (
        select(DailyRegister)
        .where(DailyRegister.class_id == class_id)
        .order_by(DailyRegister.register_date.desc())
    )
    if date_from is not None:
        stmt = stmt.where(DailyRegister.register_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(DailyRegister.register_date <= date_to)
    if register_status is not None:
        stmt = stmt.where(DailyRegister.status == register_status)

    rows = db.scalars(stmt).all()
    return [DailyRegisterListItem.model_validate(row) for row in rows]


def build_register_summary(
    db: Session,
    *,
    class_id: int,
    register_date: date,
) -> DailyRegisterSummary:
    register = load_register(db, class_id, register_date)

    present = late = absent = excused = unmarked = 0
    full_uniform = incomplete_uniform = 0
    hw_completed = hw_incomplete = hw_excused = 0
    percents: list[Decimal] = []

    if register is None:
        from app.services.daily_register import list_active_class_students

        total = len(list_active_class_students(db, class_id))
        return DailyRegisterSummary(
            class_id=class_id,
            register_date=register_date,
            status=None,
            register_id=None,
            total_students=total,
            present_count=0,
            late_count=0,
            absent_count=0,
            excused_count=0,
            unmarked_count=total,
            full_uniform_count=0,
            incomplete_uniform_count=0,
            homework_completed_count=0,
            homework_incomplete_count=0,
            homework_excused_count=0,
            class_average_percent=None,
        )

    attendance_map = {a.student_id: a for a in register.attendance_records}
    uniform_map = {u.student_id: u for u in register.uniform_records}
    homework_map = {h.student_id: h for h in register.homework_records}
    student_ids = set(attendance_map) | set(uniform_map) | set(homework_map)
    total = len(student_ids)

    rule = None
    try:
        rule = get_active_earning_rule(db)
    except ValueError:
        rule = None

    for student_id in student_ids:
        att = attendance_map.get(student_id)
        uni = uniform_map.get(student_id)
        hw = homework_map.get(student_id)

        if att is None:
            unmarked += 1
            continue

        if att.status == AttendanceStatus.PRESENT:
            present += 1
        elif att.status == AttendanceStatus.LATE:
            late += 1
        elif att.status == AttendanceStatus.ABSENT:
            absent += 1
        elif att.status == AttendanceStatus.EXCUSED:
            excused += 1

        if att.status != AttendanceStatus.ABSENT:
            if uni and uni.is_full_uniform is True:
                full_uniform += 1
            elif uni and uni.is_full_uniform is False:
                incomplete_uniform += 1

            if hw and hw.status == HomeworkStatus.COMPLETED:
                hw_completed += 1
            elif hw and hw.status == HomeworkStatus.INCOMPLETE:
                hw_incomplete += 1
            elif hw and hw.status == HomeworkStatus.EXCUSED:
                hw_excused += 1

        if rule is not None:
            percents.append(
                calculate_daily_percent(
                    attendance_status=att.status,
                    is_full_uniform=uni.is_full_uniform if uni else None,
                    homework_status=hw.status if hw else None,
                    rule=rule,
                )
            )

    average = None
    if percents:
        average = (sum(percents) / Decimal(len(percents))).quantize(Decimal("0.01"))

    return DailyRegisterSummary(
        class_id=class_id,
        register_date=register_date,
        status=register.status,
        register_id=register.id,
        total_students=total,
        present_count=present,
        late_count=late,
        absent_count=absent,
        excused_count=excused,
        unmarked_count=unmarked,
        full_uniform_count=full_uniform,
        incomplete_uniform_count=incomplete_uniform,
        homework_completed_count=hw_completed,
        homework_incomplete_count=hw_incomplete,
        homework_excused_count=hw_excused,
        class_average_percent=average,
    )


def owner_type_for_user(user: User) -> WalletOwnerType:
    if user.role == UserRole.ADMIN:
        return WalletOwnerType.ADMIN
    if user.role == UserRole.TEACHER:
        return WalletOwnerType.TEACHER
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="This user role does not have a personal wallet in V1",
    )


def get_wallet_by_owner(
    db: Session,
    *,
    owner_type: WalletOwnerType,
    owner_id: int,
    recent_limit: int = 10,
) -> Wallet:
    wallet = db.scalar(
        select(Wallet).where(
            Wallet.owner_type == owner_type,
            Wallet.owner_id == owner_id,
        )
    )
    if wallet is None:
        # Return a virtual empty wallet object only if we create it?
        # Better: create on read for teacher/admin self-view consistency.
        from app.services.wallet_earning import get_or_create_wallet

        wallet = get_or_create_wallet(db, owner_type=owner_type, owner_id=owner_id)
        db.commit()
        db.refresh(wallet)

    # Attach recent txs via query (not huge relationship load)
    txs = db.scalars(
        select(WalletTransaction)
        .where(WalletTransaction.wallet_id == wallet.id)
        .order_by(WalletTransaction.created_at.desc(), WalletTransaction.id.desc())
        .limit(recent_limit)
    ).all()
    wallet.recent_transactions = list(txs)  # type: ignore[attr-defined]
    return wallet


def assert_can_view_student_wallet(db: Session, user: User, student: Student) -> None:
    if user.role == UserRole.ADMIN:
        return
    school_class = get_class_or_404(db, student.class_id)
    assert_can_access_class(user, school_class)


def assert_can_view_wallet(db: Session, user: User, wallet: Wallet) -> None:
    if user.role == UserRole.ADMIN:
        return

    if wallet.owner_type == WalletOwnerType.TEACHER and wallet.owner_id == user.id:
        return

    if wallet.owner_type == WalletOwnerType.STUDENT:
        student = db.get(Student, wallet.owner_id)
        if student is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
        assert_can_view_student_wallet(db, user, student)
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this wallet",
    )


def list_wallet_transactions(
    db: Session,
    *,
    wallet_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[WalletTransaction]:
    return list(
        db.scalars(
            select(WalletTransaction)
            .where(WalletTransaction.wallet_id == wallet_id)
            .order_by(WalletTransaction.created_at.desc(), WalletTransaction.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


def list_student_earnings(
    db: Session,
    *,
    current_user: User,
    class_id: int | None = None,
    recent_limit: int = 5,
) -> list[StudentEarningPublic]:
    """
    Students visible to the user with wallet balance + lifetime credits.

    - Admin: all active students (optional class filter)
    - Teacher: only students in their assigned classes
    """
    stmt = (
        select(Student)
        .options(joinedload(Student.school_class))
        .where(Student.status == StudentStatus.ACTIVE)
        .order_by(Student.last_name, Student.first_name)
    )

    if current_user.role == UserRole.TEACHER:
        stmt = stmt.join(SchoolClass, Student.class_id == SchoolClass.id).where(
            SchoolClass.teacher_id == current_user.id,
            SchoolClass.is_active.is_(True),
        )
    elif current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view student earnings",
        )

    if class_id is not None:
        if current_user.role == UserRole.TEACHER:
            school_class = get_class_or_404(db, class_id)
            assert_can_access_class(current_user, school_class)
        stmt = stmt.where(Student.class_id == class_id)

    students = list(db.scalars(stmt).unique().all())
    if not students:
        return []

    student_ids = [s.id for s in students]
    wallets = list(
        db.scalars(
            select(Wallet).where(
                Wallet.owner_type == WalletOwnerType.STUDENT,
                Wallet.owner_id.in_(student_ids),
            )
        ).all()
    )
    wallet_by_student = {w.owner_id: w for w in wallets}
    wallet_ids = [w.id for w in wallets]

    credit_totals: dict[int, int] = {}
    last_credit_at: dict[int, object] = {}
    if wallet_ids:
        rows = db.execute(
            select(
                WalletTransaction.wallet_id,
                func.coalesce(func.sum(WalletTransaction.amount), 0),
                func.max(WalletTransaction.created_at),
            )
            .where(
                WalletTransaction.wallet_id.in_(wallet_ids),
                WalletTransaction.tx_type == WalletTxType.CREDIT,
            )
            .group_by(WalletTransaction.wallet_id)
        ).all()
        for wallet_id, total, max_created in rows:
            credit_totals[wallet_id] = int(total or 0)
            last_credit_at[wallet_id] = max_created

    recent_by_wallet: dict[int, list[WalletTransaction]] = {wid: [] for wid in wallet_ids}
    if wallet_ids and recent_limit > 0:
        recent_rows = list(
            db.scalars(
                select(WalletTransaction)
                .where(WalletTransaction.wallet_id.in_(wallet_ids))
                .order_by(
                    WalletTransaction.wallet_id,
                    WalletTransaction.created_at.desc(),
                    WalletTransaction.id.desc(),
                )
            ).all()
        )
        for tx in recent_rows:
            bucket = recent_by_wallet.setdefault(tx.wallet_id, [])
            if len(bucket) < recent_limit:
                bucket.append(tx)

    results: list[StudentEarningPublic] = []
    for student in students:
        school_class = student.school_class
        wallet = wallet_by_student.get(student.id)
        wallet_id = wallet.id if wallet else None
        results.append(
            StudentEarningPublic(
                student_id=student.id,
                student_number=student.student_number,
                first_name=student.first_name,
                last_name=student.last_name,
                class_id=student.class_id,
                grade=school_class.grade if school_class else 0,
                class_name=school_class.class_name if school_class else "",
                wallet_id=wallet_id,
                balance=wallet.balance if wallet else 0,
                lifetime_credits=credit_totals.get(wallet_id, 0) if wallet_id else 0,
                last_credit_at=last_credit_at.get(wallet_id) if wallet_id else None,
                recent_transactions=[
                    WalletTransactionPublic.model_validate(tx)
                    for tx in (recent_by_wallet.get(wallet_id, []) if wallet_id else [])
                ],
            )
        )

    # Highest balance first, then name
    results.sort(key=lambda row: (-row.balance, row.last_name.lower(), row.first_name.lower()))
    return results
