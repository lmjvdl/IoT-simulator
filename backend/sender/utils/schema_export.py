"""Convert Schema models into a portable JSON dictionary."""

from __future__ import annotations

from typing import Any

from sender.models import Field, FieldGeneratorConfig, Schema


def _generator_to_dict(config: FieldGeneratorConfig) -> dict[str, Any]:
    """Serialize a field generator config, omitting empty optional values."""
    data: dict[str, Any] = {"mode": config.mode}

    if config.fixed_value != "":
        data["fixed_value"] = config.fixed_value
    if config.minimum_value is not None:
        data["minimum_value"] = config.minimum_value
    if config.maximum_value is not None:
        data["maximum_value"] = config.maximum_value
    if config.step_value is not None:
        data["step_value"] = config.step_value

    return data


def _field_to_dict(
    field: Field,
    generators_by_field_id: dict[int, FieldGeneratorConfig] | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "name": field.name,
        "path": field.path or field.name,
        "data_type": field.data_type,
        "min_value": field.min_value,
        "max_value": field.max_value,
        "required": field.required,
    }

    if generators_by_field_id is not None:
        config = generators_by_field_id.get(field.pk)
        if config is not None:
            data["generator"] = _generator_to_dict(config)

    return data


def schema_to_dict(schema: Schema, *, include_generators: bool = True) -> dict[str, Any]:
    """
    Build the portable schema export dictionary.

    Generators live on Profiles. When include_generators is True, the first
    related profile's FieldGeneratorConfig rows are attached per field (if any).
    """
    generators_by_field_id: dict[int, FieldGeneratorConfig] | None = None

    if include_generators:
        profile = (
            schema.profiles.prefetch_related("generator_configs")
            .order_by("pk")
            .first()
        )
        if profile is not None:
            generators_by_field_id = {
                cfg.field_id: cfg for cfg in profile.generator_configs.all()
            }

    fields = schema.fields.all()
    return {
        "schema": {
            "name": schema.name,
            "description": schema.description or "",
        },
        "fields": [
            _field_to_dict(field, generators_by_field_id) for field in fields
        ],
    }
