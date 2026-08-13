from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.enums import WalletOwnerType
from app.models.student import Student
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.registers import StudentEarningPublic, WalletPublic, WalletTransactionPublic
from app.services.register_ops import (
    assert_can_view_student_wallet,
    assert_can_view_wallet,
    get_wallet_by_owner,
    list_student_earnings,
    list_wallet_transactions,
    owner_type_for_user,
)
from app.services.wallet_earning import get_or_create_wallet

router = APIRouter(tags=["wallets"])


def _to_wallet_public(wallet: Wallet, transactions: list) -> WalletPublic:
    return WalletPublic(
        id=wallet.id,
        owner_type=wallet.owner_type,
        owner_id=wallet.owner_id,
        balance=wallet.balance,
        is_active=wallet.is_active,
        recent_transactions=[
            WalletTransactionPublic.model_validate(tx) for tx in transactions
        ],
    )


@router.get("/wallets/students/earnings", response_model=list[StudentEarningPublic])
def get_student_earnings_board(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    class_id: int | None = Query(default=None),
) -> list[StudentEarningPublic]:
    """
    Board of students and their wallet earnings.

    Admin sees all active students; teachers see only their classes.
    """
    return list_student_earnings(db, current_user=current_user, class_id=class_id)


@router.get("/wallets/me", response_model=WalletPublic)
def get_my_wallet(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WalletPublic:
    """Current teacher/admin wallet with recent transactions."""
    owner_type = owner_type_for_user(current_user)
    wallet = get_wallet_by_owner(
        db,
        owner_type=owner_type,
        owner_id=current_user.id,
        recent_limit=10,
    )
    return _to_wallet_public(wallet, getattr(wallet, "recent_transactions", []))


@router.get("/students/{student_id}/wallet", response_model=WalletPublic)
def get_student_wallet(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WalletPublic:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    assert_can_view_student_wallet(db, current_user, student)

    wallet = get_or_create_wallet(
        db,
        owner_type=WalletOwnerType.STUDENT,
        owner_id=student.id,
    )
    db.commit()
    db.refresh(wallet)

    txs = list_wallet_transactions(db, wallet_id=wallet.id, limit=10, offset=0)
    return _to_wallet_public(wallet, txs)


@router.get("/wallets/{wallet_id}/transactions", response_model=list[WalletTransactionPublic])
def get_wallet_transactions(
    wallet_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[WalletTransactionPublic]:
    wallet = db.get(Wallet, wallet_id)
    if wallet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found")

    assert_can_view_wallet(db, current_user, wallet)
    txs = list_wallet_transactions(db, wallet_id=wallet.id, limit=limit, offset=offset)
    return [WalletTransactionPublic.model_validate(tx) for tx in txs]
