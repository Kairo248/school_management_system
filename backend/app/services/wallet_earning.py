from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import (
    AttendanceStatus,
    HomeworkStatus,
    WalletOwnerType,
    WalletTxType,
)
from app.models.wallet import Wallet, WalletEarningRule, WalletTransaction


REFERENCE_DAILY_REGISTER = "daily_register"


def get_active_earning_rule(db: Session) -> WalletEarningRule:
    """
    Prefer wallet earning rules for the currently active term.
    Fallback: any active wallet_earning_rules row.
    """
    from app.models.term import Term

    active_term = db.scalar(select(Term).where(Term.is_active.is_(True)))
    if active_term is not None:
        rule = db.scalar(
            select(WalletEarningRule).where(
                WalletEarningRule.term_id == active_term.id,
                WalletEarningRule.is_active.is_(True),
            )
        )
        if rule is not None:
            return rule

    rule = db.scalar(
        select(WalletEarningRule)
        .where(WalletEarningRule.is_active.is_(True))
        .order_by(WalletEarningRule.id.desc())
    )
    if rule is None:
        raise ValueError(
            "No active wallet earning rules found. Configure them under /terms "
            "or run: python -m scripts.seed_term_rules"
        )
    return rule


def calculate_daily_percent(
    *,
    attendance_status: AttendanceStatus,
    is_full_uniform: bool | None,
    homework_status: HomeworkStatus | None,
    rule: WalletEarningRule,
) -> Decimal:
    """
    Weighted daily performance percent (0-100).

    Attendance portion: present, late, or excused
    Uniform portion: full uniform only (skipped/false when absent)
    Homework portion: completed or excused
    """
    total = Decimal(rule.attendance_weight) + Decimal(rule.uniform_weight) + Decimal(
        rule.homework_weight
    )
    if total <= 0:
        return Decimal("0")

    earned = Decimal("0")

    if attendance_status in {
        AttendanceStatus.PRESENT,
        AttendanceStatus.LATE,
        AttendanceStatus.EXCUSED,
    }:
        earned += Decimal(rule.attendance_weight)

    # Absent students do not earn uniform/homework portions
    if attendance_status != AttendanceStatus.ABSENT:
        if is_full_uniform is True:
            earned += Decimal(rule.uniform_weight)
        if homework_status in {HomeworkStatus.COMPLETED, HomeworkStatus.EXCUSED}:
            earned += Decimal(rule.homework_weight)

    return (earned / total * Decimal("100")).quantize(Decimal("0.01"))


def get_or_create_wallet(
    db: Session,
    *,
    owner_type: WalletOwnerType,
    owner_id: int,
) -> Wallet:
    wallet = db.scalar(
        select(Wallet).where(
            Wallet.owner_type == owner_type,
            Wallet.owner_id == owner_id,
        )
    )
    if wallet is None:
        wallet = Wallet(
            owner_type=owner_type,
            owner_id=owner_id,
            balance=0,
            is_active=True,
        )
        db.add(wallet)
        db.flush()
    return wallet


def credit_wallet(
    db: Session,
    *,
    wallet: Wallet,
    amount: int,
    reason: str,
    reference_type: str,
    reference_id: int,
    created_by: int | None,
) -> WalletTransaction | None:
    """
    Credit points and write a ledger row.

    Returns None if amount is 0.
    Relies on unique (wallet_id, reference_type, reference_id, tx_type)
    to prevent double-pay.
    """
    if amount <= 0:
        return None

    wallet.balance += amount
    tx = WalletTransaction(
        wallet_id=wallet.id,
        tx_type=WalletTxType.CREDIT,
        amount=amount,
        balance_after=wallet.balance,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        created_by=created_by,
    )
    db.add(tx)
    return tx
