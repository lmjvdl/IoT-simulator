"""Build a sample nested payload preview from a Schema's fields."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Any

from sender.models import Field, Schema


def sample_value_for_field(field: Field) -> Any:
    """Return a realistic placeholder value for preview rendering."""
    data_type = field.data_type

    if data_type == Field.DataType.BOOLEAN:
        return True

    if data_type == Field.DataType.STRING:
        return field.name

    if data_type == Field.DataType.DATETIME:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if data_type == Field.DataType.INTEGER:
        if field.min_value is not None and field.max_value is not None:
            return int((field.min_value + field.max_value) / 2)
        if field.min_value is not None:
            return int(field.min_value)
        if field.max_value is not None:
            return int(field.max_value)
        return 0

    if data_type == Field.DataType.NUMBER:
        if field.min_value is not None and field.max_value is not None:
            mid = (field.min_value + field.max_value) / 2
            return round(mid, 2)
        if field.min_value is not None:
            return float(field.min_value)
        if field.max_value is not None:
            return float(field.max_value)
        return 0.0

    return None


def build_sample_payload(schema: Schema) -> dict[str, Any]:
    """
    Nest field sample values by path (same rules as the JS JSON builder).

    Blank path falls back to the field name.
    """
    root: dict[str, Any] = {}

    for field in schema.fields.all():
        path = field.effective_path()
        parts = [part for part in path.split(".") if part]
        if not parts:
            continue

        current: dict[str, Any] = root
        for key in parts[:-1]:
            next_node = current.get(key)
            if not isinstance(next_node, dict):
                next_node = {}
                current[key] = next_node
            current = next_node

        current[parts[-1]] = sample_value_for_field(field)

    return root


def payload_max_depth(value: Any, depth: int = 1) -> int:
    if not isinstance(value, dict) or not value:
        return depth
    return max(payload_max_depth(child, depth + 1) for child in value.values())


def _render_json_node(value: Any, path: str, indent: int) -> str:
    pad = "  " * indent
    child_pad = "  " * (indent + 1)

    if isinstance(value, dict):
        if not value:
            return f'<span class="json-punct">{{}}</span>'

        lines = [f'<span class="json-punct">{{</span>']
        items = list(value.items())
        for index, (key, child) in enumerate(items):
            child_path = f"{path}.{key}" if path else key
            comma = "," if index < len(items) - 1 else ""
            rendered = _render_json_node(child, child_path, indent + 1)
            safe_key = html.escape(key)
            lines.append(
                f'{child_pad}<span class="json-line" data-json-path="{html.escape(child_path)}">'
                f'<span class="json-key">"{safe_key}"</span>'
                f'<span class="json-punct">: </span>{rendered}{comma}'
                f"</span>"
            )
        lines.append(f"{pad}<span class=\"json-punct\">}}</span>")
        return "\n".join(lines)

    path_attr = f' data-json-path="{html.escape(path)}"' if path else ""

    if isinstance(value, bool):
        token = "true" if value else "false"
        return (
            f'<span class="json-line json-leaf"{path_attr}>'
            f'<span class="json-bool">{token}</span></span>'
        )

    if isinstance(value, int) and not isinstance(value, bool):
        return (
            f'<span class="json-line json-leaf"{path_attr}>'
            f'<span class="json-number">{value}</span></span>'
        )

    if isinstance(value, float):
        text = f"{value:g}"
        return (
            f'<span class="json-line json-leaf"{path_attr}>'
            f'<span class="json-number">{html.escape(text)}</span></span>'
        )

    if value is None:
        return (
            f'<span class="json-line json-leaf"{path_attr}>'
            f'<span class="json-null">null</span></span>'
        )

    safe = html.escape(str(value))
    return (
        f'<span class="json-line json-leaf"{path_attr}>'
        f'<span class="json-string">"{safe}"</span></span>'
    )


def render_preview_html(payload: dict[str, Any]) -> str:
    """Return safe HTML for a syntax-colored nested JSON preview."""
    return _render_json_node(payload, "", 0)


def schema_preview_context(schema: Schema) -> dict[str, Any]:
    """Context bits for the schema detail preview panel."""
    payload = build_sample_payload(schema)
    field_count = len(list(schema.fields.all()))
    return {
        "preview_payload": payload,
        "preview_html": render_preview_html(payload) if payload else "",
        "preview_json_text": json.dumps(payload, indent=2, ensure_ascii=False),
        "preview_field_count": field_count,
        "preview_depth": payload_max_depth(payload) if payload else 0,
    }
