from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ConsentStatus, Gender, StudentStatus


class StudentCreate(BaseModel):
    """Manual single-student create (admin)."""

    student_number: str = Field(min_length=1, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date
    gender: Gender
    class_id: int
    guardian_name: str = Field(min_length=1, max_length=150)
    guardian_phone: str = Field(min_length=1, max_length=30)
    consent_status: ConsentStatus = ConsentStatus.PENDING


class StudentUpdate(BaseModel):
    student_number: str | None = Field(default=None, min_length=1, max_length=50)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    gender: Gender | None = None
    class_id: int | None = None
    guardian_name: str | None = Field(default=None, min_length=1, max_length=150)
    guardian_phone: str | None = Field(default=None, min_length=1, max_length=30)
    consent_status: ConsentStatus | None = None
    status: StudentStatus | None = None


class StudentClassSummary(BaseModel):
    id: int
    grade: int
    class_name: str

    model_config = {"from_attributes": True}


class StudentPublic(BaseModel):
    id: int
    student_number: str
    first_name: str
    last_name: str
    date_of_birth: date
    gender: Gender
    class_id: int
    guardian_name: str
    guardian_phone: str
    consent_status: ConsentStatus
    status: StudentStatus
    school_class: StudentClassSummary | None = None

    model_config = {"from_attributes": True}


class ImportRowError(BaseModel):
    row: int
    field: str
    error: str


class StudentImportResult(BaseModel):
    imported_count: int
    message: str


class StudentImportRowsRequest(BaseModel):
    """
    Rows already parsed by the frontend from Excel/CSV.

    Keys should match template headers. Values may be strings/numbers.
    """

    rows: list[dict[str, Any]] = Field(min_length=1)


class OcrExtractedStudent(BaseModel):
    """One student draft extracted (or prepared) from a scanned form."""

    student_number: str = ""
    first_name: str = ""
    last_name: str = ""
    date_of_birth: str = ""
    gender: str = ""
    grade: str = ""
    class_name: str = ""
    guardian_name: str = ""
    guardian_phone: str = ""
    consent_status: str = ""


class OcrExtractResult(BaseModel):
    provider: str
    message: str
    rows: list[OcrExtractedStudent]
    needs_review: bool = True
