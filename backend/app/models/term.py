from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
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
from app.models.enums import TermPointsStatus


class Term(Base):
    """Academic period used for reports and scoring windows."""

    __tablename__ = "terms"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    term_name: Mapped[str] = mapped_column(String(100), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    point_rules = relationship("PointRule", back_populates="term")
    student_term_points = relationship("StudentTermPoints", back_populates="term")
    wallet_earning_rules = relationship("WalletEarningRule", back_populates="term")


class PointRule(Base):
    """
    Configurable term report weights.

    Example: attendance 40, homework 30, uniform 30.
    Backend will validate that weights total 100.
    """

    __tablename__ = "point_rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    term_id: Mapped[int] = mapped_column(
        ForeignKey("terms.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    attendance_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    homework_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    uniform_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    term = relationship("Term", back_populates="point_rules")


class StudentTermPoints(Base):
    """Calculated end-of-term scores, optionally approved by a teacher/admin."""

    __tablename__ = "student_term_points"
    __table_args__ = (
        UniqueConstraint("student_id", "term_id", name="uq_student_term_points"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    term_id: Mapped[int] = mapped_column(
        ForeignKey("terms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attendance_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=0)
    homework_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=0)
    uniform_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=0)
    total_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=0)
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[TermPointsStatus] = mapped_column(
        Enum(TermPointsStatus, name="term_points_status"),
        nullable=False,
        default=TermPointsStatus.CALCULATED,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    student = relationship("Student", back_populates="term_points")
    term = relationship("Term", back_populates="student_term_points")
    approver = relationship("User")
