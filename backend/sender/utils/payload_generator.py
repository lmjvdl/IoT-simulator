"""Server-side payload generation (mirrors browser IoTGenerator + IoTJSONBuilder)."""

from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Any


def _round_for_type(value: float, data_type: str) -> float | int:
    if data_type == "integer":
        return int(round(value))
    if data_type == "number":
        return round(value, 2)
    return value


def _normalize_datetime_format(fmt: str | None) -> str:
    if fmt in ("unix_seconds", "unix_milliseconds"):
        return fmt
    return "iso"


def generate_datetime(fmt: str | None = None) -> str | int:
    resolved = _normalize_datetime_format(fmt)
    now = datetime.now(timezone.utc)
    if resolved == "unix_seconds":
        return int(now.timestamp())
    if resolved == "unix_milliseconds":
        return int(now.timestamp() * 1000)
    return now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def generate_fixed(config: dict[str, Any], data_type: str) -> Any:
    raw = config.get("value")
    if raw is None or raw == "":
        return None

    if data_type == "boolean":
        return raw is True or raw == "true"
    if data_type == "integer":
        return int(float(raw))
    if data_type == "number":
        return _round_for_type(float(raw), data_type)
    return str(raw)


def generate_random(config: dict[str, Any], data_type: str) -> Any:
    minimum = float(config["min"])
    maximum = float(config["max"])

    if data_type == "integer":
        # Match JS: Math.ceil(min) / Math.floor(max)
        min_int = math.ceil(minimum)
        max_int = math.floor(maximum)
        if max_int < min_int:
            return min_int
        return random.randint(min_int, max_int)

    return _round_for_type(random.uniform(minimum, maximum), data_type)


class IncrementState:
    """Mutable per-field increment counters for a running simulation."""

    def __init__(self) -> None:
        self._values: dict[str, float] = {}

    def next_value(self, field_key: str, config: dict[str, Any], data_type: str) -> Any:
        minimum = float(config["min"])
        maximum = float(config["max"])
        step = float(config["step"])

        current = self._values.get(field_key, minimum)
        if current < minimum or current > maximum:
            current = minimum

        value = _round_for_type(current, data_type)
        nxt = _round_for_type(current + step, data_type)
        if float(nxt) > maximum:
            nxt = minimum
        self._values[field_key] = float(nxt)
        return value


def generate_value(
    field_key: str,
    mode: str,
    config: dict[str, Any],
    data_type: str,
    increment_state: IncrementState | None = None,
) -> Any:
    mode = mode or "fixed"

    if data_type == "datetime":
        return generate_datetime(config.get("value"))

    if mode == "fixed":
        return generate_fixed(config, data_type)
    if mode == "random":
        return generate_random(config, data_type)
    if mode == "increment":
        state = increment_state or IncrementState()
        return state.next_value(field_key, config, data_type)
    return None


def build_nested_object(fields: list[dict[str, Any]]) -> dict[str, Any]:
    """Nest flat path/value pairs into a JSON object (same rules as JS)."""
    root: dict[str, Any] = {}

    for item in fields:
        if not item or item.get("path") is None:
            continue
        path = str(item["path"]).strip()
        if not path:
            continue
        parts = path.split(".")
        if not parts or any(part == "" for part in parts):
            continue

        current = root
        for key in parts[:-1]:
            next_node = current.get(key)
            if not isinstance(next_node, dict):
                next_node = {}
                current[key] = next_node
            current = next_node
        current[parts[-1]] = item.get("value")

    return root


def snapshot_item_to_config(item: dict[str, Any], data_type: str) -> tuple[str, dict[str, Any]]:
    """Convert a builder/API snapshot row into (mode, config) for generate_value."""
    mode = item.get("mode") or "fixed"

    if data_type == "datetime" or mode == "fixed":
        return mode, {"value": item.get("fixed_value", "")}

    if mode == "random":
        return mode, {
            "min": item.get("minimum_value"),
            "max": item.get("maximum_value"),
        }

    if mode == "increment":
        return mode, {
            "min": item.get("minimum_value"),
            "max": item.get("maximum_value"),
            "step": item.get("step_value"),
        }

    return mode, {"value": item.get("fixed_value", "")}


def build_payload_from_snapshot(
    fields: list[Any],
    snapshot: list[dict[str, Any]],
    increment_state: IncrementState,
) -> dict[str, Any]:
    """
    Build a nested payload from schema Field rows + generator snapshot.

    ``fields`` are Field model instances (need .pk, .name, .path, .data_type, .required).
    ``snapshot`` items: field_id, mode, fixed_value, minimum_value, maximum_value, step_value.
    """
    by_field_id = {int(item["field_id"]): item for item in snapshot if "field_id" in item}
    pairs: list[dict[str, Any]] = []

    for field in fields:
        item = by_field_id.get(field.pk)
        if item is None:
            # Sensible defaults when a field has no generator config.
            if field.data_type == "datetime":
                mode, config = "fixed", {"value": "iso"}
            elif field.data_type in ("number", "integer"):
                mode, config = "random", {
                    "min": field.min_value if field.min_value is not None else 0,
                    "max": field.max_value if field.max_value is not None else 100,
                }
            elif field.data_type == "boolean":
                mode, config = "fixed", {"value": "true"}
            else:
                mode, config = "fixed", {"value": field.name if field.required else ""}
        else:
            mode, config = snapshot_item_to_config(item, field.data_type)

        value = generate_value(
            str(field.pk),
            mode,
            config,
            field.data_type,
            increment_state=increment_state,
        )
        if value is None and not field.required:
            continue

        path = (field.path or "").strip() or field.name
        pairs.append({"path": path, "value": value})

    return build_nested_object(pairs)
