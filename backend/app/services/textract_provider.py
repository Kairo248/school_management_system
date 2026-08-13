"""
Amazon Textract provider for Path 2 student intake scans.

- single: AnalyzeDocument FORMS + QUERIES → one student
- group: AnalyzeDocument TABLES → multiple students (CSV-style sheet)

Sync JPEG/PNG bytes (max 5 MB). PDF requires S3 (AWS_TEXTRACT_S3_BUCKET).
Textract is not in af-south-1 — use a supported region such as eu-west-1.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Literal

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.schemas.students import OcrExtractedStudent
from app.services.ocr_extract import OcrExtractError

TEXTRACT_SYNC_MAX_BYTES = 5 * 1024 * 1024
FormMode = Literal["single", "group"]

FIELD_QUERIES: list[tuple[str, str]] = [
    ("student_number", "What is the student number?"),
    ("first_name", "What is the first name?"),
    ("last_name", "What is the last name?"),
    ("date_of_birth", "What is the date of birth?"),
    ("gender", "What gender is selected or written?"),
    ("grade", "What is the grade number?"),
    ("class_name", "What is the class name?"),
    ("guardian_name", "What is the guardian name?"),
    ("guardian_phone", "What is the guardian phone number?"),
    ("consent_status", "What consent status is selected or written?"),
]

STUDENT_FIELDS = (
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
)

FORM_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "student_number": ("student number", "student_number", "learner number", "admission number"),
    "first_name": ("first name", "firstname", "name", "learner first name"),
    "last_name": ("last name", "lastname", "surname", "family name"),
    "date_of_birth": ("date of birth", "dob", "birth date", "birthday"),
    "gender": ("gender", "sex"),
    "grade": ("grade", "grade number"),
    "class_name": ("class name", "class", "class_name"),
    "guardian_name": ("guardian name", "parent name", "guardian"),
    "guardian_phone": ("guardian phone", "phone", "contact", "guardian cellphone"),
    "consent_status": ("consent status", "consent", "parental consent"),
}


def _normalize_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _clean_value(text: str) -> str:
    value = (text or "").strip()
    value = re.sub(r"\s+", " ", value)
    value = value.replace("☐", "").replace("☑", "").replace("✓", "").strip()
    return value


def _map_form_key(raw_key: str) -> str | None:
    key = _normalize_key(raw_key)
    if not key:
        return None
    # Skip row-index column on group sheets
    if key in {"", "#", "no", "number", "row"}:
        return None
    for field, aliases in FORM_KEY_ALIASES.items():
        for alias in aliases:
            if key == alias or key.startswith(alias) or alias in key:
                return field
    # Exact snake_case headers from our printed group sheet
    compact = key.replace(" ", "_")
    if compact in STUDENT_FIELDS:
        return compact
    return None


def _blocks_by_id(blocks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {b["Id"]: b for b in blocks if "Id" in b}


def _relationship_ids(block: dict[str, Any], rel_type: str) -> list[str]:
    ids: list[str] = []
    for rel in block.get("Relationships") or []:
        if rel.get("Type") == rel_type:
            ids.extend(rel.get("Ids") or [])
    return ids


def _text_from_ids(block_map: dict[str, dict[str, Any]], ids: list[str]) -> str:
    parts: list[str] = []
    for block_id in ids:
        block = block_map.get(block_id)
        if not block:
            continue
        if block.get("BlockType") == "WORD":
            parts.append(block.get("Text") or "")
        elif block.get("BlockType") == "SELECTION_ELEMENT":
            if block.get("SelectionStatus") == "SELECTED":
                parts.append("SELECTED")
        elif block.get("BlockType") == "LINE":
            parts.append(block.get("Text") or "")
        else:
            child_ids = _relationship_ids(block, "CHILD")
            nested = _text_from_ids(block_map, child_ids)
            if nested:
                parts.append(nested)
    return _clean_value(" ".join(p for p in parts if p))


def _extract_queries(blocks: list[dict[str, Any]]) -> dict[str, str]:
    block_map = _blocks_by_id(blocks)
    out: dict[str, str] = {}
    alias_by_query_id = {alias: question for alias, question in FIELD_QUERIES}
    for block in blocks:
        if block.get("BlockType") != "QUERY":
            continue
        query = block.get("Query") or {}
        alias = query.get("Alias") or ""
        answer_ids = _relationship_ids(block, "ANSWER")
        if not answer_ids:
            continue
        answer_text = ""
        for answer_id in answer_ids:
            answer_block = block_map.get(answer_id)
            if not answer_block:
                continue
            if answer_block.get("Text"):
                answer_text = _clean_value(answer_block["Text"])
            else:
                answer_text = _text_from_ids(
                    block_map, _relationship_ids(answer_block, "CHILD")
                )
            if answer_text:
                break
        field = alias if alias in alias_by_query_id else None
        if field and answer_text:
            out[field] = answer_text
    return out


def _extract_forms(blocks: list[dict[str, Any]]) -> dict[str, str]:
    block_map = _blocks_by_id(blocks)
    out: dict[str, str] = {}

    for block in blocks:
        if block.get("BlockType") != "KEY_VALUE_SET":
            continue
        if "KEY" not in (block.get("EntityTypes") or []):
            continue

        key_text = _text_from_ids(block_map, _relationship_ids(block, "CHILD"))
        value_ids = _relationship_ids(block, "VALUE")
        value_text = ""
        for value_id in value_ids:
            value_block = block_map.get(value_id)
            if not value_block:
                continue
            value_text = _text_from_ids(
                block_map, _relationship_ids(value_block, "CHILD")
            )
            if value_text:
                break

        field = _map_form_key(key_text)
        if field and value_text and value_text != "SELECTED":
            out.setdefault(field, value_text)
    return out


def _extract_table_rows(blocks: list[dict[str, Any]]) -> list[OcrExtractedStudent]:
    """
    Parse Textract TABLE blocks into student rows.

    Expects a header row whose cells map to our import column names.
    """
    block_map = _blocks_by_id(blocks)
    table_blocks = [b for b in blocks if b.get("BlockType") == "TABLE"]
    if not table_blocks:
        return []

    best_rows: list[OcrExtractedStudent] = []

    for table in table_blocks:
        cell_ids = _relationship_ids(table, "CHILD")
        grid: dict[tuple[int, int], str] = {}
        max_row = 0
        max_col = 0

        for cell_id in cell_ids:
            cell = block_map.get(cell_id)
            if not cell or cell.get("BlockType") != "CELL":
                continue
            row_index = int(cell.get("RowIndex") or 0)
            col_index = int(cell.get("ColumnIndex") or 0)
            if row_index < 1 or col_index < 1:
                continue
            text = _text_from_ids(block_map, _relationship_ids(cell, "CHILD"))
            grid[(row_index, col_index)] = text
            max_row = max(max_row, row_index)
            max_col = max(max_col, col_index)

        if max_row < 2 or max_col < 1:
            continue

        # Find header row (usually row 1)
        header_map: dict[int, str] = {}
        for col in range(1, max_col + 1):
            mapped = _map_form_key(grid.get((1, col), ""))
            if mapped:
                header_map[col] = mapped

        if len(header_map) < 3:
            # Try row 2 if first row is a title
            header_map = {}
            for col in range(1, max_col + 1):
                mapped = _map_form_key(grid.get((2, col), ""))
                if mapped:
                    header_map[col] = mapped
            data_start = 3 if header_map else 2
        else:
            data_start = 2

        if len(header_map) < 3:
            continue

        rows: list[OcrExtractedStudent] = []
        for row_index in range(data_start, max_row + 1):
            fields = {field: "" for field in STUDENT_FIELDS}
            for col, field in header_map.items():
                fields[field] = grid.get((row_index, col), "")
            if not any(str(v).strip() for v in fields.values()):
                continue
            rows.append(_row_from_fields(fields))

        if len(rows) > len(best_rows):
            best_rows = rows

    return best_rows


def _row_from_fields(fields: dict[str, str]) -> OcrExtractedStudent:
    return OcrExtractedStudent(
        student_number=fields.get("student_number", ""),
        first_name=fields.get("first_name", ""),
        last_name=fields.get("last_name", ""),
        date_of_birth=fields.get("date_of_birth", ""),
        gender=fields.get("gender", ""),
        grade=fields.get("grade", ""),
        class_name=fields.get("class_name", ""),
        guardian_name=fields.get("guardian_name", ""),
        guardian_phone=fields.get("guardian_phone", ""),
        consent_status=fields.get("consent_status", ""),
    )


def _blank_rows(count: int) -> list[OcrExtractedStudent]:
    return [OcrExtractedStudent() for _ in range(count)]


def _build_client():
    kwargs: dict[str, Any] = {"region_name": (settings.aws_region or "eu-west-1").strip()}
    access_key = (settings.aws_access_key_id or "").strip()
    secret_key = (settings.aws_secret_access_key or "").strip()
    if access_key and secret_key:
        kwargs["aws_access_key_id"] = access_key
        kwargs["aws_secret_access_key"] = secret_key
    return boto3.client("textract", **kwargs)


def _build_s3_client():
    kwargs: dict[str, Any] = {"region_name": (settings.aws_region or "eu-west-1").strip()}
    access_key = (settings.aws_access_key_id or "").strip()
    secret_key = (settings.aws_secret_access_key or "").strip()
    if access_key and secret_key:
        kwargs["aws_access_key_id"] = access_key
        kwargs["aws_secret_access_key"] = secret_key
    return boto3.client("s3", **kwargs)


def _analyze_document(
    document: dict[str, Any],
    *,
    form_mode: FormMode,
) -> dict[str, Any]:
    client = _build_client()
    if form_mode == "group":
        feature_types = ["TABLES"]
        analyze_kwargs: dict[str, Any] = {
            "Document": document,
            "FeatureTypes": feature_types,
        }
    else:
        queries = [
            {"Text": question, "Alias": alias} for alias, question in FIELD_QUERIES
        ]
        analyze_kwargs = {
            "Document": document,
            "FeatureTypes": ["FORMS", "QUERIES"],
            "QueriesConfig": {"Queries": queries},
        }

    try:
        return client.analyze_document(**analyze_kwargs)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        message = exc.response.get("Error", {}).get("Message", str(exc))
        if code in {
            "UnrecognizedClientException",
            "InvalidClientTokenId",
            "InvalidSignatureException",
            "SignatureDoesNotMatch",
        }:
            raise OcrExtractError(
                f"AWS rejected the access key/secret ({code}). "
                "Re-copy both values from IAM (no quotes/spaces), restart the API, "
                "and make sure the key is Active."
            ) from None
        if code == "AccessDeniedException":
            raise OcrExtractError(
                "AWS credentials work, but this user is denied Textract. "
                "Attach a policy allowing textract:AnalyzeDocument "
                "(and use region eu-west-1)."
            ) from None
        if code == "InvalidS3ObjectException":
            raise OcrExtractError(
                "Textract could not read the S3 object. Check bucket region and IAM."
            ) from None
        if code == "UnsupportedDocumentException":
            raise OcrExtractError(
                "Unsupported document for Textract. Use a clear JPG or PNG scan."
            ) from None
        raise OcrExtractError(f"Textract error ({code or 'unknown'}): {message}") from None
    except BotoCoreError as exc:
        raise OcrExtractError(f"Could not reach AWS Textract: {exc}") from None


def _load_document_response(
    *,
    filename: str,
    content_type: str | None,
    data: bytes,
    form_mode: FormMode,
) -> dict[str, Any]:
    normalized_type = (content_type or "").split(";")[0].strip().lower()
    name = (filename or "").lower()
    is_pdf = normalized_type == "application/pdf" or name.endswith(".pdf")
    is_image = (
        normalized_type in {"image/jpeg", "image/jpg", "image/png"}
        or name.endswith((".jpg", ".jpeg", ".png"))
    )
    is_webp = normalized_type == "image/webp" or name.endswith(".webp")

    if is_webp:
        raise OcrExtractError(
            "Textract does not support WEBP. Please upload a JPG or PNG scan."
        )

    if is_pdf:
        bucket = (settings.aws_textract_s3_bucket or "").strip()
        if not bucket:
            raise OcrExtractError(
                "PDF scans need S3 for Textract. Set AWS_TEXTRACT_S3_BUCKET, "
                "or upload a JPG/PNG instead."
            )
        key = f"ocr-uploads/{uuid.uuid4().hex}-{name or 'scan.pdf'}"
        try:
            _build_s3_client().put_object(
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType="application/pdf",
            )
        except ClientError as exc:
            raise OcrExtractError(
                f"Could not upload PDF to S3: {exc.response.get('Error', {}).get('Message', exc)}"
            ) from None
        return _analyze_document(
            {"S3Object": {"Bucket": bucket, "Name": key}},
            form_mode=form_mode,
        )

    if is_image:
        if len(data) > TEXTRACT_SYNC_MAX_BYTES:
            raise OcrExtractError(
                "Image too large for Textract sync (max 5 MB). Compress or resize the scan."
            )
        return _analyze_document({"Bytes": data}, form_mode=form_mode)

    raise OcrExtractError(
        "Textract accepts JPG/PNG (or PDF via S3). Upload a supported scan."
    )


def extract_table_field_rows(
    *,
    filename: str,
    content_type: str | None,
    data: bytes,
    header_aliases: dict[str, tuple[str, ...]],
    min_mapped_headers: int = 2,
) -> list[dict[str, str]]:
    """
    Run Textract TABLES and return data rows as field→value dicts.

    header_aliases maps canonical field name → acceptable header labels.
    """
    response = _load_document_response(
        filename=filename,
        content_type=content_type,
        data=data,
        form_mode="group",
    )
    blocks = response.get("Blocks") or []
    return _extract_mapped_table_rows(
        blocks,
        header_aliases=header_aliases,
        min_mapped_headers=min_mapped_headers,
    )


def _map_header(raw_key: str, header_aliases: dict[str, tuple[str, ...]]) -> str | None:
    key = _normalize_key(raw_key)
    if not key or key in {"", "#", "no", "number", "row"}:
        return None
    compact = key.replace(" ", "_")
    if compact in header_aliases:
        return compact
    for field, aliases in header_aliases.items():
        for alias in aliases:
            if key == alias or key.startswith(alias) or alias in key:
                return field
    return None


def _extract_mapped_table_rows(
    blocks: list[dict[str, Any]],
    *,
    header_aliases: dict[str, tuple[str, ...]],
    min_mapped_headers: int,
) -> list[dict[str, str]]:
    block_map = _blocks_by_id(blocks)
    table_blocks = [b for b in blocks if b.get("BlockType") == "TABLE"]
    if not table_blocks:
        return []

    best_rows: list[dict[str, str]] = []

    for table in table_blocks:
        cell_ids = _relationship_ids(table, "CHILD")
        grid: dict[tuple[int, int], str] = {}
        max_row = 0
        max_col = 0

        for cell_id in cell_ids:
            cell = block_map.get(cell_id)
            if not cell or cell.get("BlockType") != "CELL":
                continue
            row_index = int(cell.get("RowIndex") or 0)
            col_index = int(cell.get("ColumnIndex") or 0)
            if row_index < 1 or col_index < 1:
                continue
            text = _text_from_ids(block_map, _relationship_ids(cell, "CHILD"))
            grid[(row_index, col_index)] = text
            max_row = max(max_row, row_index)
            max_col = max(max_col, col_index)

        if max_row < 2 or max_col < 1:
            continue

        header_map: dict[int, str] = {}
        for col in range(1, max_col + 1):
            mapped = _map_header(grid.get((1, col), ""), header_aliases)
            if mapped:
                header_map[col] = mapped

        data_start = 2
        if len(header_map) < min_mapped_headers:
            header_map = {}
            for col in range(1, max_col + 1):
                mapped = _map_header(grid.get((2, col), ""), header_aliases)
                if mapped:
                    header_map[col] = mapped
            data_start = 3 if header_map else 2

        if len(header_map) < min_mapped_headers:
            continue

        rows: list[dict[str, str]] = []
        for row_index in range(data_start, max_row + 1):
            fields = {field: "" for field in header_aliases}
            for col, field in header_map.items():
                fields[field] = grid.get((row_index, col), "")
            if not any(str(v).strip() for v in fields.values()):
                continue
            rows.append(fields)

        if len(rows) > len(best_rows):
            best_rows = rows

    return best_rows

def extract_with_textract(
    *,
    filename: str,
    content_type: str | None,
    data: bytes,
    form_mode: FormMode = "single",
) -> list[OcrExtractedStudent]:
    response = _load_document_response(
        filename=filename,
        content_type=content_type,
        data=data,
        form_mode=form_mode,
    )
    blocks = response.get("Blocks") or []

    if form_mode == "group":
        rows = _extract_table_rows(blocks)
        if rows:
            return rows
        return _blank_rows(3)

    fields: dict[str, str] = {}
    fields.update(_extract_forms(blocks))
    fields.update({k: v for k, v in _extract_queries(blocks).items() if v})
    return [_row_from_fields(fields)]
