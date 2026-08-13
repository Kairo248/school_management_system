from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import (
    AttendanceStatus,
    HomeworkStatus,
    RegisterStatus,
    WalletOwnerType,
    WalletTxType,
)


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class RegisterEntryInput(BaseModel):
    student_id: int
    attendance_status: AttendanceStatus
    is_full_uniform: bool | None = None
    missing_items: str | None = Field(default=None, max_length=255)
    uniform_notes: str | None = None
    homework_status: HomeworkStatus | None = None
    homework_remarks: str | None = None

    @field_validator("missing_items", "uniform_notes", "homework_remarks", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return _blank_to_none(value)
        return value


class DailyRegisterSaveRequest(BaseModel):
    status: RegisterStatus
    entries: list[RegisterEntryInput] = Field(min_length=1)


class RegisterEntryPublic(BaseModel):
    student_id: int
    student_number: str
    first_name: str
    last_name: str
    attendance_status: AttendanceStatus | None = None
    is_full_uniform: bool | None = None
    missing_items: str | None = None
    uniform_notes: str | None = None
    homework_status: HomeworkStatus | None = None
    homework_remarks: str | None = None


class WalletCreditSummary(BaseModel):
    student_id: int | None = None
    owner_type: str
    points: int
    daily_percent: Decimal | None = None


class DailyRegisterPublic(BaseModel):
    id: int
    class_id: int
    register_date: date
    teacher_id: int
    status: RegisterStatus
    submitted_at: datetime | None
    entries: list[RegisterEntryPublic]
    wallet_credits: list[WalletCreditSummary] | None = None
    class_average_percent: Decimal | None = None


class DailyRegisterListItem(BaseModel):
    id: int
    class_id: int
    register_date: date
    teacher_id: int
    status: RegisterStatus
    submitted_at: datetime | None

    model_config = {"from_attributes": True}


class DailyRegisterSummary(BaseModel):
    class_id: int
    register_date: date
    status: RegisterStatus | None
    register_id: int | None
    total_students: int
    present_count: int
    late_count: int
    absent_count: int
    excused_count: int
    unmarked_count: int
    full_uniform_count: int
    incomplete_uniform_count: int
    homework_completed_count: int
    homework_incomplete_count: int
    homework_excused_count: int
    class_average_percent: Decimal | None = None


class WalletTransactionPublic(BaseModel):
    id: int
    tx_type: WalletTxType
    amount: int
    balance_after: int
    reason: str
    reference_type: str | None
    reference_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class WalletPublic(BaseModel):
    id: int
    owner_type: WalletOwnerType
    owner_id: int
    balance: int
    is_active: bool
    recent_transactions: list[WalletTransactionPublic] = []

    model_config = {"from_attributes": True}


class StudentEarningPublic(BaseModel):
    """Student + wallet earnings summary for the earnings board."""

    student_id: int
    student_number: str
    first_name: str
    last_name: str
    class_id: int
    grade: int
    class_name: str
    wallet_id: int | None = None
    balance: int = 0
    lifetime_credits: int = 0
    last_credit_at: datetime | None = None
    recent_transactions: list[WalletTransactionPublic] = []


class RegisterOcrMarkDraft(BaseModel):
    """One learner's marks extracted (or prepared) from a scanned register."""

    student_id: int
    student_number: str
    first_name: str
    last_name: str
    attendance_status: AttendanceStatus | None = None
    is_full_uniform: bool | None = None
    missing_items: str | None = None
    homework_status: HomeworkStatus | None = None


class RegisterOcrExtractResult(BaseModel):
    provider: str
    message: str
    marks: list[RegisterOcrMarkDraft]
    unmatched_rows: list[str] = []
    needs_review: bool = True
