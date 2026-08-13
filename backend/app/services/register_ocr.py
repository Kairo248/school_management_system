"""
Path 2-style OCR for daily class registers.

Print mark sheet → scan → Textract TABLES → draft marks matched to class roster.
Saving still goes through the normal daily-register PUT endpoint.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import AttendanceStatus, HomeworkStatus
from app.models.student import Student
from app.schemas.registers import RegisterOcrExtractResult, RegisterOcrMarkDraft
from app.services.daily_register import list_active_class_students
from app.services.ocr_extract import OcrExtractError, MAX_OCR_UPLOAD_BYTES, ALLOWED_OCR_CONTENT_TYPES

REGISTER_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "student_number": ("student number", "student_number", "learner number", "admission"),
    "first_name": ("first name", "firstname", "name"),
    "last_name": ("last name", "lastname", "surname"),
    "attendance_status": ("attendance", "attendance status", "attend", "status"),
    "is_full_uniform": ("uniform", "full uniform", "is_full_uniform"),
    "missing_items": ("missing items", "missing", "uniform missing"),
    "homework_status": ("homework", "homework status", "hw"),
}

ATTENDANCE_ALIASES = {
    "present": AttendanceStatus.PRESENT,
    "p": AttendanceStatus.PRESENT,
    "late": AttendanceStatus.LATE,
    "l": AttendanceStatus.LATE,
    "absent": AttendanceStatus.ABSENT,
    "a": AttendanceStatus.ABSENT,
    "excused": AttendanceStatus.EXCUSED,
    "e": AttendanceStatus.EXCUSED,
}

UNIFORM_TRUE = {"full", "yes", "y", "true", "1", "complete", "ok"}
UNIFORM_FALSE = {"incomplete", "no", "n", "false", "0", "partial", "missing"}

HOMEWORK_ALIASES = {
    "completed": HomeworkStatus.COMPLETED,
    "complete": HomeworkStatus.COMPLETED,
    "done": HomeworkStatus.COMPLETED,
    "c": HomeworkStatus.COMPLETED,
    "incomplete": HomeworkStatus.INCOMPLETE,
    "not done": HomeworkStatus.INCOMPLETE,
    "i": HomeworkStatus.INCOMPLETE,
    "excused": HomeworkStatus.EXCUSED,
    "e": HomeworkStatus.EXCUSED,
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _parse_attendance(value: str) -> AttendanceStatus | None:
    key = _norm(value)
    return ATTENDANCE_ALIASES.get(key)


def _parse_uniform(value: str) -> bool | None:
    key = _norm(value)
    if not key:
        return None
    if key in UNIFORM_TRUE:
        return True
    if key in UNIFORM_FALSE:
        return False
    return None


def _parse_homework(value: str) -> HomeworkStatus | None:
    key = _norm(value)
    return HOMEWORK_ALIASES.get(key)


def _match_student(
    students: list[Student],
    *,
    student_number: str,
    first_name: str,
    last_name: str,
) -> Student | None:
    number = _norm(student_number).replace(" ", "")
    if number:
        for student in students:
            if _norm(student.student_number).replace(" ", "") == number:
                return student

    first = _norm(first_name)
    last = _norm(last_name)
    if first and last:
        for student in students:
            if _norm(student.first_name) == first and _norm(student.last_name) == last:
                return student
    return None


def extract_register_marks_from_scan(
    db: Session,
    *,
    class_id: int,
    filename: str,
    content_type: str | None,
    data: bytes,
) -> RegisterOcrExtractResult:
    if not data:
        raise OcrExtractError("Uploaded file is empty.")
    if len(data) > MAX_OCR_UPLOAD_BYTES:
        raise OcrExtractError("File too large. Maximum size is 8 MB.")

    normalized_type = (content_type or "").split(";")[0].strip().lower()
    name = (filename or "").lower()
    looks_allowed = normalized_type in ALLOWED_OCR_CONTENT_TYPES or name.endswith(
        (".jpg", ".jpeg", ".png", ".webp", ".pdf")
    )
    if not looks_allowed:
        raise OcrExtractError(
            "Unsupported file type. Upload a JPG, PNG, WEBP, or PDF scan of the register."
        )

    students = list_active_class_students(db, class_id)
    if not students:
        raise OcrExtractError("Class has no active students.")

    provider = (settings.ocr_provider or "mock").strip().lower()
    unmatched: list[str] = []
    drafts: list[RegisterOcrMarkDraft] = []

    if provider == "mock":
        # Leave marks empty so teacher fills from the scan preview.
        for student in students:
            drafts.append(
                RegisterOcrMarkDraft(
                    student_id=student.id,
                    student_number=student.student_number,
                    first_name=student.first_name,
                    last_name=student.last_name,
                )
            )
        return RegisterOcrExtractResult(
            provider="mock",
            message=(
                "Scan received (mock OCR). Fill marks below from the sheet, then save. "
                "Set OCR_PROVIDER=textract to extract table marks automatically."
            ),
            marks=drafts,
            unmatched_rows=unmatched,
            needs_review=True,
        )

    if provider != "textract":
        raise OcrExtractError(f"Unknown OCR_PROVIDER '{provider}'. Use mock or textract.")

    from app.services.textract_provider import extract_table_field_rows

    raw_rows = extract_table_field_rows(
        filename=filename,
        content_type=content_type,
        data=data,
        header_aliases=REGISTER_HEADER_ALIASES,
        min_mapped_headers=2,
    )

    matched_ids: set[int] = set()
    by_id: dict[int, RegisterOcrMarkDraft] = {
        s.id: RegisterOcrMarkDraft(
            student_id=s.id,
            student_number=s.student_number,
            first_name=s.first_name,
            last_name=s.last_name,
        )
        for s in students
    }

    for raw in raw_rows:
        student = _match_student(
            students,
            student_number=raw.get("student_number", ""),
            first_name=raw.get("first_name", ""),
            last_name=raw.get("last_name", ""),
        )
        if student is None:
            label = (
                raw.get("student_number")
                or f"{raw.get('first_name', '')} {raw.get('last_name', '')}".strip()
                or "unknown row"
            )
            unmatched.append(label)
            continue

        draft = by_id[student.id]
        attendance = _parse_attendance(raw.get("attendance_status", ""))
        uniform = _parse_uniform(raw.get("is_full_uniform", ""))
        homework = _parse_homework(raw.get("homework_status", ""))
        missing = (raw.get("missing_items") or "").strip() or None

        if attendance is not None:
            draft.attendance_status = attendance
        if attendance == AttendanceStatus.ABSENT:
            draft.is_full_uniform = None
            draft.missing_items = None
            draft.homework_status = None
        else:
            if uniform is not None:
                draft.is_full_uniform = uniform
            if missing and uniform is False:
                draft.missing_items = missing
            elif missing and draft.is_full_uniform is False:
                draft.missing_items = missing
            if homework is not None:
                draft.homework_status = homework

        matched_ids.add(student.id)

    drafts = list(by_id.values())
    filled = sum(
        1
        for d in drafts
        if d.attendance_status is not None
        or d.is_full_uniform is not None
        or d.homework_status is not None
    )

    return RegisterOcrExtractResult(
        provider="textract",
        message=(
            f"Textract matched marks for {len(matched_ids)} learner(s), "
            f"{filled} with extracted values. Review before save/submit."
        ),
        marks=drafts,
        unmatched_rows=unmatched,
        needs_review=True,
    )
