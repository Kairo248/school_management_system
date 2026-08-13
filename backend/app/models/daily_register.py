from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import RegisterStatus


class DailyRegister(Base):
    """
    Header for one class on one date.

    Analogy: the cover page of that day's register book page.
    Detail rows live in attendance / uniform / homework tables.
    """

    __tablename__ = "daily_registers"
    __table_args__ = (
        UniqueConstraint("class_id", "register_date", name="uq_daily_registers_class_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    register_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[RegisterStatus] = mapped_column(
        Enum(RegisterStatus, name="register_status"),
        nullable=False,
        default=RegisterStatus.DRAFT,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    school_class = relationship("SchoolClass", back_populates="daily_registers")
    teacher = relationship("User", back_populates="submitted_registers")
    attendance_records = relationship(
        "Attendance",
        back_populates="daily_register",
        cascade="all, delete-orphan",
    )
    uniform_records = relationship(
        "UniformRecord",
        back_populates="daily_register",
        cascade="all, delete-orphan",
    )
    homework_records = relationship(
        "HomeworkRecord",
        back_populates="daily_register",
        cascade="all, delete-orphan",
    )
