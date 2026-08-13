from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class TermCreate(BaseModel):
    term_name: str = Field(min_length=1, max_length=100)
    year: int = Field(ge=2000, le=2100)
    start_date: date
    end_date: date
    activate: bool = False  # optionally activate immediately on create

    @model_validator(mode="after")
    def validate_dates(self) -> "TermCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class TermUpdate(BaseModel):
    term_name: str | None = Field(default=None, min_length=1, max_length=100)
    year: int | None = Field(default=None, ge=2000, le=2100)
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "TermUpdate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("end_date must be on or after start_date")
        return self


class PointRulesUpsert(BaseModel):
    attendance_weight: int = Field(ge=0, le=100)
    homework_weight: int = Field(ge=0, le=100)
    uniform_weight: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_total(self) -> "PointRulesUpsert":
        total = self.attendance_weight + self.homework_weight + self.uniform_weight
        if total != 100:
            raise ValueError(f"Point rule weights must total 100 (got {total})")
        return self


class WalletEarningRulesUpsert(BaseModel):
    attendance_weight: Decimal = Field(ge=0, le=100)
    uniform_weight: Decimal = Field(ge=0, le=100)
    homework_weight: Decimal = Field(ge=0, le=100)
    student_points_per_100: int = Field(gt=0, le=10000)
    teacher_points_per_100: int = Field(gt=0, le=10000)

    @model_validator(mode="after")
    def validate_total(self) -> "WalletEarningRulesUpsert":
        total = self.attendance_weight + self.uniform_weight + self.homework_weight
        if abs(total - Decimal("100")) > Decimal("0.01"):
            raise ValueError(f"Wallet earning weights must total 100 (got {total})")
        return self


class PointRulesPublic(BaseModel):
    id: int
    term_id: int
    attendance_weight: int
    homework_weight: int
    uniform_weight: int

    model_config = {"from_attributes": True}


class WalletEarningRulesPublic(BaseModel):
    id: int
    term_id: int
    attendance_weight: Decimal
    uniform_weight: Decimal
    homework_weight: Decimal
    student_points_per_100: int
    teacher_points_per_100: int
    is_active: bool

    model_config = {"from_attributes": True}


class TermPublic(BaseModel):
    id: int
    term_name: str
    year: int
    start_date: date
    end_date: date
    is_active: bool
    point_rules: PointRulesPublic | None = None
    wallet_earning_rules: WalletEarningRulesPublic | None = None

    model_config = {"from_attributes": True}
