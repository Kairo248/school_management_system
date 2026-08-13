"""
Path 2 — OCR extract providers.

- mock: accept upload → blank draft row(s) for review
- textract:
    - single → FORMS + QUERIES (one student)
    - group → TABLES (multiple students from group sheet)
"""

from __future__ import annotations

from typing import Literal

from app.core.config import settings
from app.schemas.students import OcrExtractedStudent, OcrExtractResult

ALLOWED_OCR_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "application/pdf",
}

MAX_OCR_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB upload cap (Textract sync images max 5 MB)
FormMode = Literal["single", "group"]


class OcrExtractError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _blank_row() -> OcrExtractedStudent:
    return OcrExtractedStudent()


def normalize_form_mode(value: str | None) -> FormMode:
    mode = (value or "single").strip().lower()
    if mode in {"group", "multi", "multiple", "table"}:
        return "group"
    return "single"


def extract_students_from_scan(
    *,
    filename: str,
    content_type: str | None,
    data: bytes,
    form_mode: str | None = "single",
) -> OcrExtractResult:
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
            "Unsupported file type. Upload a JPG, PNG, WEBP, or PDF scan of the form."
        )

    mode = normalize_form_mode(form_mode)
    provider = (settings.ocr_provider or "mock").strip().lower()

    if provider == "mock":
        rows = [_blank_row(), _blank_row(), _blank_row()] if mode == "group" else [_blank_row()]
        return OcrExtractResult(
            provider="mock",
            message=(
                f"Scan received (mock OCR, {mode} form). Fill or correct the fields below, then save. "
                "Set OCR_PROVIDER=textract in .env to use Amazon Textract."
            ),
            rows=rows,
            needs_review=True,
        )

    if provider == "textract":
        from app.services.textract_provider import extract_with_textract

        rows = extract_with_textract(
            filename=filename,
            content_type=content_type,
            data=data,
            form_mode=mode,
        )
        filled_rows = sum(
            1
            for row in rows
            if any(str(v).strip() for v in row.model_dump().values())
        )
        return OcrExtractResult(
            provider="textract",
            message=(
                f"Textract ({mode}) drafted {len(rows)} row(s), {filled_rows} with data. "
                "Review carefully before saving — OCR can misread handwriting and cramped tables."
            ),
            rows=rows or [_blank_row()],
            needs_review=True,
        )

    raise OcrExtractError(f"Unknown OCR_PROVIDER '{provider}'. Use mock or textract.")
