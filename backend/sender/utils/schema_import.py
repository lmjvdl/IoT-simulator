"""Validate schema JSON and create database objects."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from django.db import transaction

from sender.models import Field, FieldGeneratorConfig, Schema

# Keep uploads small — schema JSON is lightweight.
MAX_UPLOAD_BYTES = 1 * 1024 * 1024  # 1 MB

SUPPORTED_DATA_TYPES = set(Field.DataType.values)
SUPPORTED_GENERATOR_MODES = set(FieldGeneratorConfig.Mode.values)

# Leaf key names that usually represent a time value.
TIME_FIELD_NAME_RE = re.compile(
    r"(?ix)"
    r"^("
    r"time|timestamp|ts|datetime|date|"
    r"created_at|updated_at|occurred_at|recorded_at|event_time|ingest_time|"
    r".*_time|.+_timestamp|.+_datetime|.+_ts|.+_at"
    r")$"
)

# ISO-8601 date or datetime (with optional time / timezone).
ISO_DATETIME_RE = re.compile(
    r"^"
    r"\d{4}-\d{2}-\d{2}"
    r"(?:[T ]\d{2}:\d{2}"
    r"(?::\d{2}(?:\.\d{1,6})?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?"
    r")?"
    r"$"
)

# Unix seconds ~2001-01-01 .. ~2100-01-01
_UNIX_SECONDS_MIN = 1_000_000_000
_UNIX_SECONDS_MAX = 4_102_444_800
# Unix milliseconds for the same window
_UNIX_MS_MIN = 1_000_000_000_000
_UNIX_MS_MAX = 4_102_444_800_000


class SchemaImportError(Exception):
    """Raised when uploaded schema JSON fails validation."""

    def __init__(self, message: str, errors: list[str] | None = None):
        self.errors = errors or ([message] if message else [])
        super().__init__(message or "; ".join(self.errors))


def _is_json_filename(name: str) -> bool:
    return bool(name) and name.lower().endswith(".json")


def read_uploaded_json(uploaded_file) -> dict[str, Any]:
    """
    Validate an uploaded file and parse it as JSON.

    Checks: presence, .json extension, size limit, UTF-8, JSON object root.
    """
    if uploaded_file is None:
        raise SchemaImportError("Please choose a JSON file to import.")

    filename = getattr(uploaded_file, "name", "") or ""
    if not _is_json_filename(filename):
        raise SchemaImportError("Only .json files are accepted.")

    size = getattr(uploaded_file, "size", None)
    if size is not None and size > MAX_UPLOAD_BYTES:
        raise SchemaImportError(
            f"File is too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."
        )

    raw = uploaded_file.read()
    if isinstance(raw, str):
        text = raw
    else:
        if len(raw) > MAX_UPLOAD_BYTES:
            raise SchemaImportError(
                f"File is too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."
            )
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SchemaImportError("File must be valid UTF-8 JSON.") from exc

    if not text.strip():
        raise SchemaImportError("Uploaded file is empty.")

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaImportError(f"Invalid JSON: {exc.msg}.") from exc

    if not isinstance(data, dict):
        raise SchemaImportError("JSON root must be an object.")

    return data


def _optional_float(value: Any, label: str, errors: list[str]) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a number.")
        return None


def _validate_generator(
    generator: Any,
    field_label: str,
    errors: list[str],
) -> dict[str, Any] | None:
    if generator is None:
        return None
    if not isinstance(generator, dict):
        errors.append(f"{field_label}: generator must be an object.")
        return None

    mode = generator.get("mode")
    if mode not in SUPPORTED_GENERATOR_MODES:
        errors.append(
            f"{field_label}: generator mode must be one of "
            f"{', '.join(sorted(SUPPORTED_GENERATOR_MODES))}."
        )
        return None

    fixed_value = generator.get("fixed_value", "")
    if fixed_value is None:
        fixed_value = ""
    else:
        fixed_value = str(fixed_value)

    minimum_value = _optional_float(
        generator.get("minimum_value"),
        f"{field_label} generator minimum_value",
        errors,
    )
    maximum_value = _optional_float(
        generator.get("maximum_value"),
        f"{field_label} generator maximum_value",
        errors,
    )
    step_value = _optional_float(
        generator.get("step_value"),
        f"{field_label} generator step_value",
        errors,
    )

    return {
        "mode": mode,
        "fixed_value": fixed_value,
        "minimum_value": minimum_value,
        "maximum_value": maximum_value,
        "step_value": step_value,
    }


def _is_portable_schema_export(data: dict[str, Any]) -> bool:
    """True when JSON looks like an exported schema (schema + fields)."""
    return isinstance(data.get("schema"), dict) and isinstance(data.get("fields"), list)


def _looks_like_time_field_name(field_key: str) -> bool:
    """True when the leaf key name suggests a datetime field."""
    key = (field_key or "").strip()
    return bool(key) and TIME_FIELD_NAME_RE.match(key) is not None


def _is_unix_timestamp_number(value: Any) -> bool:
    """True for unix seconds / milliseconds in a plausible year range."""
    if isinstance(value, bool):
        return False

    number: int | None = None
    if isinstance(value, int):
        number = value
    elif isinstance(value, float) and value.is_integer():
        number = int(value)
    elif isinstance(value, str):
        text = value.strip()
        if text.isdigit() or (text.startswith("-") and text[1:].isdigit()):
            number = int(text)

    if number is None:
        return False

    return (
        _UNIX_SECONDS_MIN <= number <= _UNIX_SECONDS_MAX
        or _UNIX_MS_MIN <= number <= _UNIX_MS_MAX
    )


def _is_iso_datetime_string(value: Any) -> bool:
    """True for ISO date/datetime strings."""
    if not isinstance(value, str):
        return False

    text = value.strip()
    if not text or ISO_DATETIME_RE.match(text) is None:
        return False

    normalized = text.replace("Z", "+00:00")
    # fromisoformat accepts "YYYY-MM-DD" and "YYYY-MM-DDTHH:MM:SS+00:00".
    # Also allow a space separator by normalizing to "T".
    if " " in normalized and "T" not in normalized:
        normalized = normalized.replace(" ", "T", 1)

    try:
        datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return True


def _looks_like_datetime_value(value: Any) -> bool:
    return _is_iso_datetime_string(value) or _is_unix_timestamp_number(value)


def _infer_data_type(value: Any, field_key: str = "") -> str:
    """
    Infer a Field data_type from a sample value.

    When the leaf key looks like a time field and the value is ISO or a unix
    timestamp, prefer ``datetime`` over string/integer.
    """
    if _looks_like_time_field_name(field_key) and _looks_like_datetime_value(value):
        return Field.DataType.DATETIME

    if isinstance(value, bool):
        return Field.DataType.BOOLEAN
    if isinstance(value, int):
        return Field.DataType.INTEGER
    if isinstance(value, float):
        return Field.DataType.NUMBER
    if isinstance(value, str):
        # ISO datetime strings even without a time-like key name.
        if _is_iso_datetime_string(value):
            return Field.DataType.DATETIME
        return Field.DataType.STRING
    return Field.DataType.STRING


def _unique_field_name(base: str, seen: set[str]) -> str:
    """Pick a unique field name, preferring the leaf path segment."""
    name = (base or "field")[:100]
    if name not in seen:
        return name

    suffix = 2
    while True:
        candidate = f"{name}_{suffix}"
        if len(candidate) > 100:
            candidate = f"{name[: 100 - len(str(suffix)) - 1]}_{suffix}"
        if candidate not in seen:
            return candidate
        suffix += 1


def infer_schema_from_sample(
    data: dict[str, Any],
    *,
    default_name: str = "Imported Schema",
) -> dict[str, Any]:
    """
    Build a portable schema payload by walking a sample JSON object.

    Nested objects become dot-notation paths (e.g. content.data.demo_mill_temp).
    Lists and null leaves are skipped.
    """
    fields: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    def walk(node: Any, prefix: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if not isinstance(key, str) or not key.strip():
                    continue
                path = f"{prefix}.{key}" if prefix else key
                if len(path) > 255:
                    continue
                if isinstance(value, dict):
                    walk(value, path)
                elif isinstance(value, list) or value is None:
                    continue
                else:
                    leaf = key.strip()
                    field_name = _unique_field_name(leaf, seen_names)
                    seen_names.add(field_name)
                    fields.append(
                        {
                            "name": field_name,
                            "path": path,
                            "data_type": _infer_data_type(value, leaf),
                            "min_value": None,
                            "max_value": None,
                            "required": True,
                            "generator": None,
                        }
                    )

    walk(data, "")

    if not fields:
        raise SchemaImportError(
            "Could not infer any fields from the JSON. "
            "Upload a sample object with scalar values, or an exported schema "
            'with "schema" and "fields".'
        )

    name = (default_name or "Imported Schema").strip() or "Imported Schema"
    return {
        "schema": {
            "name": name[:100],
            "description": "Inferred from sample JSON payload.",
        },
        "fields": fields,
    }


def validate_schema_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a portable schema JSON dictionary."""
    errors: list[str] = []

    schema_data = data.get("schema")
    if not isinstance(schema_data, dict):
        raise SchemaImportError('Missing or invalid "schema" object.')

    name = schema_data.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("Schema name is required.")
        name = ""
    else:
        name = name.strip()
        if len(name) > 100:
            errors.append("Schema name must be at most 100 characters.")

    description = schema_data.get("description", "")
    if description is None:
        description = ""
    elif not isinstance(description, str):
        errors.append("Schema description must be a string.")
        description = ""

    fields_data = data.get("fields", [])
    if fields_data is None:
        fields_data = []
    if not isinstance(fields_data, list):
        raise SchemaImportError('"fields" must be a list.')

    normalized_fields: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for index, item in enumerate(fields_data):
        label = f"Field #{index + 1}"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object.")
            continue

        field_name = item.get("name")
        if not isinstance(field_name, str) or not field_name.strip():
            errors.append(f"{label}: name is required.")
            field_name = ""
        else:
            field_name = field_name.strip()
            if len(field_name) > 100:
                errors.append(f"{label}: name must be at most 100 characters.")
            if field_name in seen_names:
                errors.append(f"{label}: duplicate field name '{field_name}'.")
            else:
                seen_names.add(field_name)
            label = f"Field '{field_name}'"

        path = item.get("path")
        if not isinstance(path, str) or not path.strip():
            errors.append(f"{label}: path is required.")
            path = ""
        else:
            path = path.strip()
            if len(path) > 255:
                errors.append(f"{label}: path must be at most 255 characters.")
            segments = path.split(".")
            if any(not segment for segment in segments):
                errors.append(
                    f"{label}: path must use dot notation with non-empty segments."
                )

        data_type = item.get("data_type")
        if data_type not in SUPPORTED_DATA_TYPES:
            errors.append(
                f"{label}: data_type must be one of "
                f"{', '.join(sorted(SUPPORTED_DATA_TYPES))}."
            )

        required = item.get("required", True)
        if not isinstance(required, bool):
            errors.append(f"{label}: required must be a boolean.")
            required = True

        min_value = _optional_float(item.get("min_value"), f"{label} min_value", errors)
        max_value = _optional_float(item.get("max_value"), f"{label} max_value", errors)

        if data_type not in Field.NUMERIC_TYPES:
            min_value = None
            max_value = None
        elif (
            min_value is not None
            and max_value is not None
            and min_value > max_value
        ):
            errors.append(f"{label}: min_value cannot be greater than max_value.")

        generator = None
        if "generator" in item and item["generator"] is not None:
            generator = _validate_generator(item["generator"], label, errors)

        normalized_fields.append(
            {
                "name": field_name,
                "path": path,
                "data_type": data_type,
                "min_value": min_value,
                "max_value": max_value,
                "required": required,
                "generator": generator,
            }
        )

    if errors:
        raise SchemaImportError(errors[0], errors=errors)

    return {
        "schema": {"name": name, "description": description},
        "fields": normalized_fields,
    }


def resolve_unique_schema_name(base_name: str) -> str:
    """
    Return a unique schema name.

    On conflict, prefer ``Name (Imported)``, then ``Name (Imported 2)``, …
    """
    if not Schema.objects.filter(name=base_name).exists():
        return base_name

    candidate = f"{base_name} (Imported)"
    if not Schema.objects.filter(name=candidate).exists():
        return candidate

    suffix = 2
    while True:
        candidate = f"{base_name} (Imported {suffix})"
        if not Schema.objects.filter(name=candidate).exists():
            return candidate
        suffix += 1


@transaction.atomic
def import_schema_from_dict(
    data: dict[str, Any],
    *,
    default_name: str | None = None,
) -> Schema:
    """
    Create Schema + Field rows from either:

    1. Portable export JSON (``schema`` + ``fields``), or
    2. A sample payload object (field paths/types inferred from values).

    Optional per-field ``generator`` blocks are validated on portable exports.
    They are not persisted here because FieldGeneratorConfig belongs to a Profile.
    """
    if _is_portable_schema_export(data):
        payload = validate_schema_payload(data)
    else:
        payload = infer_schema_from_sample(
            data,
            default_name=default_name or "Imported Schema",
        )
        # Re-run through the same validator so names/paths stay consistent.
        payload = validate_schema_payload(payload)

    unique_name = resolve_unique_schema_name(payload["schema"]["name"])

    schema = Schema.objects.create(
        name=unique_name,
        description=payload["schema"]["description"],
    )

    Field.objects.bulk_create(
        [
            Field(
                schema=schema,
                name=field_data["name"],
                path=field_data["path"],
                data_type=field_data["data_type"],
                min_value=field_data["min_value"],
                max_value=field_data["max_value"],
                required=field_data["required"],
            )
            for field_data in payload["fields"]
        ]
    )

    return schema
