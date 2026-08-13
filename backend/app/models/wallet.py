from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import WalletOwnerType, WalletTxType


class Wallet(Base):
    """
    Points wallet for a student or user (teacher/admin).

    balance = current total
    wallet_transactions = history/receipts
    """

    __tablename__ = "wallets"
    __table_args__ = (
        UniqueConstraint("owner_type", "owner_id", name="uq_wallets_owner"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_type: Mapped[WalletOwnerType] = mapped_column(
        Enum(WalletOwnerType, name="wallet_owner_type"),
        nullable=False,
        index=True,
    )
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    transactions = relationship(
        "WalletTransaction",
        back_populates="wallet",
        cascade="all, delete-orphan",
    )


class WalletTransaction(Base):
    """
    Ledger entry for a wallet.

    Never change wallet.balance without inserting a transaction row.
    """

    __tablename__ = "wallet_transactions"
    __table_args__ = (
        # Prevents double-pay for the same register/event
        UniqueConstraint(
            "wallet_id",
            "reference_type",
            "reference_id",
            "tx_type",
            name="uq_wallet_tx_reference",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    wallet_id: Mapped[int] = mapped_column(
        ForeignKey("wallets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tx_type: Mapped[WalletTxType] = mapped_column(
        Enum(WalletTxType, name="wallet_tx_type"),
        nullable=False,
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    wallet = relationship("Wallet", back_populates="transactions")
    creator = relationship("User")


class WalletEarningRule(Base):
    """
    Configurable rules for converting daily % into wallet points.

    Admin auto-earn is intentionally omitted in V1.
    """

    __tablename__ = "wallet_earning_rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    term_id: Mapped[int] = mapped_column(
        ForeignKey("terms.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    attendance_weight: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("33.33")
    )
    uniform_weight: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("33.33")
    )
    homework_weight: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("33.34")
    )
    student_points_per_100: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    teacher_points_per_100: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    term = relationship("Term", back_populates="wallet_earning_rules")
