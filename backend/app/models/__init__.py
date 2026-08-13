"""
Import all models here so Alembic and SQLAlchemy see every table.

If a model is not imported, it may not be created in migrations.
"""

from app.models.attendance import Attendance
from app.models.daily_register import DailyRegister
from app.models.homework_record import HomeworkRecord
from app.models.school_class import SchoolClass
from app.models.student import Student
from app.models.term import PointRule, StudentTermPoints, Term
from app.models.uniform_record import UniformRecord
from app.models.user import User
from app.models.wallet import Wallet, WalletEarningRule, WalletTransaction

__all__ = [
    "User",
    "SchoolClass",
    "Student",
    "DailyRegister",
    "Attendance",
    "UniformRecord",
    "HomeworkRecord",
    "Term",
    "PointRule",
    "StudentTermPoints",
    "Wallet",
    "WalletTransaction",
    "WalletEarningRule",
]
