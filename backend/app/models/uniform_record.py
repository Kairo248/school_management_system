from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UniformRecord(Base):
    """One student's uniform check for a daily register."""

    __tablename__ = "uniform_records"
    __table_args__ = (
        UniqueConstraint(
            "daily_register_id",
            "student_id",
            name="uq_uniform_register_student",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    daily_register_id: Mapped[int] = mapped_column(
        ForeignKey("daily_registers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_full_uniform: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    missing_items: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    daily_register = relationship("DailyRegister", back_populates="uniform_records")
    student = relationship("Student", back_populates="uniform_records")
