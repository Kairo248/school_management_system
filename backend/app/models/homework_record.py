from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import HomeworkStatus


class HomeworkRecord(Base):
    """
    One student's homework outcome for a daily register.

    V1: no subject column — one homework status per student per day.
    """

    __tablename__ = "homework_records"
    __table_args__ = (
        UniqueConstraint(
            "daily_register_id",
            "student_id",
            name="uq_homework_register_student",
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
    status: Mapped[HomeworkStatus | None] = mapped_column(
        Enum(HomeworkStatus, name="homework_status"),
        nullable=True,
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    daily_register = relationship("DailyRegister", back_populates="homework_records")
    student = relationship("Student", back_populates="homework_records")
