import json

from django import forms

from .models import Endpoint, Field, FieldGeneratorConfig, Profile, Schema


class EndpointForm(forms.ModelForm):
    class Meta:
        model = Endpoint
        fields = ["name", "url", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "url": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "ws://localhost:8000/ws/ or wss://...",
                }
            ),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def clean_url(self):
        url = self.cleaned_data["url"].strip()
        if not (url.startswith("ws://") or url.startswith("wss://")):
            raise forms.ValidationError(
                "WebSocket URL must start with ws:// or wss://."
            )
        return url


class SchemaForm(forms.ModelForm):
    class Meta:
        model = Schema
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


class SchemaImportForm(forms.Form):
    """Upload a portable schema JSON file."""

    json_file = forms.FileField(
        label="JSON File",
        widget=forms.FileInput(
            attrs={
                "class": "form-control",
                "accept": ".json,application/json",
            }
        ),
    )


class FieldForm(forms.ModelForm):
    class Meta:
        model = Field
        fields = ["name", "path", "data_type", "min_value", "max_value", "required"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "temperature",
                }
            ),
            "path": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "sensors.temperature.value",
                }
            ),
            "data_type": forms.Select(attrs={"class": "form-select"}),
            "min_value": forms.NumberInput(attrs={"class": "form-control", "step": "any"}),
            "max_value": forms.NumberInput(attrs={"class": "form-control", "step": "any"}),
            "required": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_path(self):
        path = (self.cleaned_data.get("path") or "").strip()
        if not path:
            return ""

        segments = path.split(".")
        if any(not segment for segment in segments):
            raise forms.ValidationError(
                "JSON path must use dot notation with non-empty segments "
                "(e.g. sensors.temperature.value)."
            )
        return path

    def clean(self):
        cleaned = super().clean()
        data_type = cleaned.get("data_type")
        min_value = cleaned.get("min_value")
        max_value = cleaned.get("max_value")

        # Min/max only apply to numeric types; clear them for string/boolean/datetime.
        if data_type not in Field.NUMERIC_TYPES:
            cleaned["min_value"] = None
            cleaned["max_value"] = None
            return cleaned

        if min_value is not None and max_value is not None and min_value > max_value:
            self.add_error(
                "min_value",
                "Minimum value cannot be greater than maximum value.",
            )
        return cleaned


class ProfileForm(forms.ModelForm):
    """Create/edit a profile's identity and linked endpoint/schema."""

    # Optional JSON from Payload Builder when saving generator settings.
    configs_json = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Profile
        fields = ["name", "description", "endpoint", "schema"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "endpoint": forms.Select(attrs={"class": "form-select"}),
            "schema": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Profile name is required.")
        return name

    def clean_configs_json(self):
        raw = self.cleaned_data.get("configs_json") or ""
        raw = raw.strip()
        if not raw:
            return []

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise forms.ValidationError("Generator configuration is invalid JSON.") from exc

        if not isinstance(data, list):
            raise forms.ValidationError("Generator configuration must be a list.")

        return data

    def clean(self):
        cleaned = super().clean()
        schema = cleaned.get("schema")
        configs = cleaned.get("configs_json") or []

        if not schema or not configs:
            return cleaned

        fields_by_id = {field.pk: field for field in schema.fields.all()}
        validated = []

        for index, item in enumerate(configs):
            if not isinstance(item, dict):
                self.add_error(
                    "configs_json",
                    f"Generator config #{index + 1} must be an object.",
                )
                continue

            field_id = item.get("field_id")
            mode = item.get("mode") or FieldGeneratorConfig.Mode.FIXED

            field = fields_by_id.get(field_id)
            if field is None:
                self.add_error(
                    "configs_json",
                    f"Field id {field_id} does not belong to the selected schema.",
                )
                continue

            if mode not in FieldGeneratorConfig.Mode.values:
                self.add_error(
                    "configs_json",
                    f"Unknown generator mode: {mode}.",
                )
                continue
            fixed_value = item.get("fixed_value", "")
            if fixed_value is None:
                fixed_value = ""
            fixed_value = str(fixed_value)

            minimum_value = item.get("minimum_value")
            maximum_value = item.get("maximum_value")
            step_value = item.get("step_value")

            # Datetime: current-time only; format stored in fixed_value.
            if field.data_type == Field.DataType.DATETIME:
                if mode != FieldGeneratorConfig.Mode.FIXED:
                    self.add_error(
                        "configs_json",
                        f"Datetime field id {field_id} only supports current-time generation.",
                    )
                    continue
                if fixed_value not in FieldGeneratorConfig.DATETIME_FORMAT_LABELS:
                    fixed_value = "iso"
                validated.append(
                    {
                        "field_id": field_id,
                        "mode": FieldGeneratorConfig.Mode.FIXED,
                        "fixed_value": fixed_value,
                        "minimum_value": None,
                        "maximum_value": None,
                        "step_value": None,
                    }
                )
                continue

            # Non-numeric fields never use random/increment numeric bounds.
            if field.data_type not in Field.NUMERIC_TYPES:
                if mode != FieldGeneratorConfig.Mode.FIXED:
                    self.add_error(
                        "configs_json",
                        f"Field id {field_id} only supports Fixed mode.",
                    )
                    continue
                validated.append(
                    {
                        "field_id": field_id,
                        "mode": FieldGeneratorConfig.Mode.FIXED,
                        "fixed_value": fixed_value,
                        "minimum_value": None,
                        "maximum_value": None,
                        "step_value": None,
                    }
                )
                continue

            try:
                if minimum_value is not None and minimum_value != "":
                    minimum_value = float(minimum_value)
                else:
                    minimum_value = None
                if maximum_value is not None and maximum_value != "":
                    maximum_value = float(maximum_value)
                else:
                    maximum_value = None
                if step_value is not None and step_value != "":
                    step_value = float(step_value)
                else:
                    step_value = None
            except (TypeError, ValueError):
                self.add_error(
                    "configs_json",
                    f"Invalid numeric values for field id {field_id}.",
                )
                continue

            if mode == FieldGeneratorConfig.Mode.RANDOM:
                if minimum_value is None or maximum_value is None:
                    self.add_error(
                        "configs_json",
                        f"Random mode for field id {field_id} requires min and max.",
                    )
                    continue
                if minimum_value > maximum_value:
                    self.add_error(
                        "configs_json",
                        f"Random mode for field id {field_id}: min cannot exceed max.",
                    )
                    continue
            elif mode == FieldGeneratorConfig.Mode.INCREMENT:
                if minimum_value is None or maximum_value is None or step_value is None:
                    self.add_error(
                        "configs_json",
                        f"Increment mode for field id {field_id} requires min, max, and step.",
                    )
                    continue
                if not (step_value > 0):
                    self.add_error(
                        "configs_json",
                        f"Increment mode for field id {field_id}: step must be greater than zero.",
                    )
                    continue
                if not (maximum_value > minimum_value):
                    self.add_error(
                        "configs_json",
                        f"Increment mode for field id {field_id}: max must be greater than min.",
                    )
                    continue

            validated.append(
                {
                    "field_id": field_id,
                    "mode": mode,
                    "fixed_value": fixed_value,
                    "minimum_value": minimum_value,
                    "maximum_value": maximum_value,
                    "step_value": step_value,
                }
            )

        cleaned["configs_json"] = validated
        return cleaned
