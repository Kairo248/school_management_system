from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class SchoolClass(Base):
    """
    A teaching group such as Grade 8 E.

    Python class cannot be named `Class` (reserved word),
    so we use SchoolClass while the DB table remains `classes`.
    """

    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("grade", "class_name", name="uq_classes_grade_class_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    teacher_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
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

    teacher = relationship("User", back_populates="taught_classes")
    students = relationship("Student", back_populates="school_class")
    daily_registers = relationship("DailyRegister", back_populates="school_class")
