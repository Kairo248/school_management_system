"""
Student bulk-import helpers.

- CSV file import still supported (stdlib csv)
- JSON row import used by Version 2 frontend (Excel filled → browser converts → API)

No openpyxl in the API.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import ConsentStatus, Gender, StudentStatus, WalletOwnerType
from app.models.school_class import SchoolClass
from app.models.student import Student
from app.models.wallet import Wallet
from app.schemas.students import ImportRowError

REQUIRED_HEADERS = [
    "student_number",
    "first_name",
    "last_name",
    "date_of_birth",
    "gender",
    "grade",
    "class_name",
    "guardian_name",
    "guardian_phone",
    "consent_status",
]

MAX_IMPORT_ROWS = 2000

EXAMPLE_ROW = [
    "STU0001",
    "John",
    "Smith",
    "2012-05-14",
    "Male",
    "8",
    "E",
    "Jane Smith",
    "0800000000",
    "Yes",
]

GENDER_ALIASES = {
    "male": Gender.MALE,
    "female": Gender.FEMALE,
    "prefer not to say": Gender.PREFER_NOT_TO_SAY,
    "prefer_not_to_say": Gender.PREFER_NOT_TO_SAY,
}

CONSENT_ALIASES = {
    "yes": ConsentStatus.YES,
    "no": ConsentStatus.NO,
    "not required": ConsentStatus.NOT_REQUIRED,
    "not_required": ConsentStatus.NOT_REQUIRED,
    "pending": ConsentStatus.PENDING,
}


class StudentImportError(Exception):
    """Raised when import validation fails. No DB changes should remain."""

    def __init__(self, errors: list[ImportRowError]):
        self.errors = errors
        super().__init__("Student import validation failed")


def build_student_import_template() -> bytes:
    """UTF-8 CSV template (optional fallback download from API)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(REQUIRED_HEADERS)
    writer.writerow(EXAMPLE_ROW)
    return buffer.getvalue().encode("utf-8-sig")


def _cell_to_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _clean_date_text(text: str) -> str:
    # Excel / Windows sometimes prefixes LTR/RTL marks
    for ch in ("\u200e", "\u200f", "\ufeff", "\u00a0"):
        text = text.replace(ch, "")
    return text.strip()


def _excel_serial_to_date(serial: float) -> date | None:
    """Convert Excel 1900-date-system serial to a date."""
    if serial < 18000 or serial > 80000:
        return None
    # Excel's epoch quirk: day 0 ~= 1899-12-30
    return (datetime(1899, 12, 30) + timedelta(days=int(serial))).date()


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _excel_serial_to_date(float(value))

    text = _clean_date_text(_cell_to_str(value))
    if not text:
        return None

    # Strip time portion: "2012/02/04 0:00:00" / "2012-02-04T00:00:00"
    if "T" in text or " " in text:
        # Keep "4 Feb 2012" for later; only strip if it looks like date+time
        lower = text.lower()
        if "t" in lower[:11] or ":" in text:
            text = text.replace("T", " ").split(" ", 1)[0].strip()

    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%m/%d/%y",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d %B %Y",
    ):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    # Unpadded: 2012/2/4
    for sep in ("-", "/", "."):
        parts = text.split(sep)
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            a, b, c = (int(parts[0]), int(parts[1]), int(parts[2]))
            try:
                if a >= 1000:
                    return date(a, b, c)
                if c >= 1000:
                    if a > 12:
                        return date(c, b, a)
                    if b > 12:
                        return date(c, a, b)
                    return date(c, b, a)
                if c < 100:
                    year = 1900 + c if c >= 70 else 2000 + c
                    if a > 12:
                        return date(year, b, a)
                    if b > 12:
                        return date(year, a, b)
                    return date(year, b, a)
            except ValueError:
                pass

    try:
        as_float = float(text)
    except ValueError:
        return None
    return _excel_serial_to_date(as_float)


def _parse_gender(value: Any) -> Gender | None:
    text = _cell_to_str(value).lower()
    if not text:
        return None
    return GENDER_ALIASES.get(text)


def _parse_consent(value: Any) -> ConsentStatus | None:
    text = _cell_to_str(value).lower()
    if not text:
        return None
    return CONSENT_ALIASES.get(text)


def import_students_from_row_dicts(db: Session, rows: list[dict[str, Any]]) -> int:
    """
    Shared importer for JSON (Version 2) and CSV-derived rows.

    Each dict should contain REQUIRED_HEADERS keys (case-insensitive keys accepted).
    """
    if not rows:
        raise StudentImportError(
            [ImportRowError(row=2, field="file", error="No student rows found")]
        )
    if len(rows) > MAX_IMPORT_ROWS:
        raise StudentImportError(
            [
                ImportRowError(
                    row=0,
                    field="file",
                    error=f"Too many rows. Maximum allowed is {MAX_IMPORT_ROWS}",
                )
            ]
        )

    normalized_rows: list[dict[str, Any]] = []
    for raw in rows:
        normalized = {str(k).strip().lower(): v for k, v in raw.items()}
        normalized_rows.append(normalized)

    # Ensure required keys exist conceptually (missing values handled per-row)
    classes = db.scalars(select(SchoolClass).where(SchoolClass.is_active.is_(True))).all()
    class_map = {(c.grade, c.class_name.strip().lower()): c for c in classes}
    existing_numbers = set(db.scalars(select(Student.student_number)).all())
    seen_in_file: set[str] = set()
    errors: list[ImportRowError] = []
    pending: list[dict[str, Any]] = []

    for offset, row in enumerate(normalized_rows, start=2):
        if all(_cell_to_str(row.get(h)) == "" for h in REQUIRED_HEADERS):
            continue

        student_number = _cell_to_str(row.get("student_number"))
        first_name = _cell_to_str(row.get("first_name"))
        last_name = _cell_to_str(row.get("last_name"))
        guardian_name = _cell_to_str(row.get("guardian_name"))
        guardian_phone = _cell_to_str(row.get("guardian_phone"))
        class_name = _cell_to_str(row.get("class_name"))
        dob = _parse_date(row.get("date_of_birth"))
        gender = _parse_gender(row.get("gender"))
        consent = _parse_consent(row.get("consent_status"))

        grade_raw = row.get("grade")
        grade: int | None
        try:
            grade_text = _cell_to_str(grade_raw)
            grade = int(float(grade_text)) if grade_text else None
        except (TypeError, ValueError):
            grade = None

        row_errors_before = len(errors)

        if not student_number:
            errors.append(ImportRowError(row=offset, field="student_number", error="Required"))
        elif student_number in seen_in_file:
            errors.append(
                ImportRowError(
                    row=offset,
                    field="student_number",
                    error="Duplicate student_number in file",
                )
            )
        elif student_number in existing_numbers:
            errors.append(
                ImportRowError(
                    row=offset,
                    field="student_number",
                    error="Student number already exists in database",
                )
            )

        if not first_name:
            errors.append(ImportRowError(row=offset, field="first_name", error="Required"))
        if not last_name:
            errors.append(ImportRowError(row=offset, field="last_name", error="Required"))
        if dob is None:
            received = _clean_date_text(_cell_to_str(row.get("date_of_birth")))
            hint = f' (got "{received}")' if received else " (empty)"
            errors.append(
                ImportRowError(
                    row=offset,
                    field="date_of_birth",
                    error=f"Invalid or missing date{hint}. Use YYYY-MM-DD or YYYY/MM/DD",
                )
            )
        if gender is None:
            errors.append(
                ImportRowError(
                    row=offset,
                    field="gender",
                    error="Must be Male, Female, or Prefer not to say",
                )
            )
        if grade is None:
            errors.append(ImportRowError(row=offset, field="grade", error="Invalid or missing grade"))
        if not class_name:
            errors.append(ImportRowError(row=offset, field="class_name", error="Required"))
        if not guardian_name:
            errors.append(ImportRowError(row=offset, field="guardian_name", error="Required"))
        if not guardian_phone:
            errors.append(ImportRowError(row=offset, field="guardian_phone", error="Required"))
        if consent is None:
            errors.append(
                ImportRowError(
                    row=offset,
                    field="consent_status",
                    error="Must be Yes, No, Not required, or Pending",
                )
            )

        school_class = None
        if grade is not None and class_name:
            school_class = class_map.get((grade, class_name.lower()))
            if school_class is None:
                errors.append(
                    ImportRowError(
                        row=offset,
                        field="class_name",
                        error=f"Active class not found for Grade {grade} {class_name}",
                    )
                )

        if len(errors) == row_errors_before:
            seen_in_file.add(student_number)
            pending.append(
                {
                    "student_number": student_number,
                    "first_name": first_name,
                    "last_name": last_name,
                    "date_of_birth": dob,
                    "gender": gender,
                    "class_id": school_class.id if school_class else None,
                    "guardian_name": guardian_name,
                    "guardian_phone": guardian_phone,
                    "consent_status": consent,
                }
            )

    if errors:
        raise StudentImportError(errors)

    if not pending:
        raise StudentImportError(
            [ImportRowError(row=2, field="file", error="No valid student rows found")]
        )

    for item in pending:
        student = Student(
            student_number=item["student_number"],
            first_name=item["first_name"],
            last_name=item["last_name"],
            date_of_birth=item["date_of_birth"],
            gender=item["gender"],
            class_id=item["class_id"],
            guardian_name=item["guardian_name"],
            guardian_phone=item["guardian_phone"],
            consent_status=item["consent_status"],
            status=StudentStatus.ACTIVE,
        )
        db.add(student)
        db.flush()
        db.add(
            Wallet(
                owner_type=WalletOwnerType.STUDENT,
                owner_id=student.id,
                balance=0,
                is_active=True,
            )
        )

    db.commit()
    return len(pending)


def import_students_from_csv(db: Session, file_bytes: bytes) -> int:
    """Parse CSV bytes, then use shared row importer."""
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise StudentImportError(
            [
                ImportRowError(
                    row=0,
                    field="file",
                    error="File must be UTF-8 CSV (Save As CSV UTF-8 from Excel)",
                )
            ]
        ) from exc

    reader = csv.reader(io.StringIO(text))
    table = list(reader)
    if not table:
        raise StudentImportError(
            [ImportRowError(row=1, field="headers", error="File is empty")]
        )

    headers = [_cell_to_str(h).lower() for h in table[0]]
    missing = [h for h in REQUIRED_HEADERS if h not in headers]
    if missing:
        raise StudentImportError(
            [
                ImportRowError(
                    row=1,
                    field="headers",
                    error=f"Missing required columns: {', '.join(missing)}",
                )
            ]
        )

    col_index = {name: headers.index(name) for name in REQUIRED_HEADERS}
    rows: list[dict[str, Any]] = []
    for raw in table[1:]:
        if not raw or all(_cell_to_str(v) == "" for v in raw):
            continue
        item = {}
        for field in REQUIRED_HEADERS:
            idx = col_index[field]
            item[field] = raw[idx] if idx < len(raw) else None
        rows.append(item)

    return import_students_from_row_dicts(db, rows)
