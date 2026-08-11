from django.db import models


class Endpoint(models.Model):
    """WebSocket destination used when sending payloads."""

    name = models.CharField(max_length=100, unique=True)
    url = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Schema(models.Model):
    """Named JSON payload schema made up of typed fields."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Field(models.Model):
    """A single typed field belonging to a Schema."""

    class DataType(models.TextChoices):
        NUMBER = "number", "Number"
        INTEGER = "integer", "Integer"
        STRING = "string", "String"
        BOOLEAN = "boolean", "Boolean"
        DATETIME = "datetime", "DateTime"

    NUMERIC_TYPES = {DataType.NUMBER, DataType.INTEGER}

    schema = models.ForeignKey(
        Schema,
        on_delete=models.CASCADE,
        related_name="fields",
    )
    name = models.CharField(max_length=100)
    # Dot-notation placement in generated JSON (e.g. sensors.temperature.value).
    # Blank falls back to `name` for flat / backward-compatible payloads.
    path = models.CharField(max_length=255, blank=True, default="")
    data_type = models.CharField(max_length=20, choices=DataType.choices)
    min_value = models.FloatField(null=True, blank=True)
    max_value = models.FloatField(null=True, blank=True)
    required = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["schema", "name"]
        unique_together = [("schema", "name")]

    def __str__(self):
        return f"{self.schema.name}.{self.name}"

    def is_numeric(self):
        return self.data_type in self.NUMERIC_TYPES

    def effective_path(self):
        """JSON path used when building nested payloads."""
        return (self.path or "").strip() or self.name


class Profile(models.Model):
    """Saved testing setup: endpoint + schema + generator settings."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    endpoint = models.ForeignKey(
        Endpoint,
        on_delete=models.CASCADE,
        related_name="profiles",
    )
    schema = models.ForeignKey(
        Schema,
        on_delete=models.CASCADE,
        related_name="profiles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class FieldGeneratorConfig(models.Model):
    """Per-field generator settings stored with a Profile."""

    class Mode(models.TextChoices):
        FIXED = "fixed", "Fixed"
        RANDOM = "random", "Random"
        INCREMENT = "increment", "Increment"

    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="generator_configs",
    )
    field = models.ForeignKey(
        Field,
        on_delete=models.CASCADE,
        related_name="generator_configs",
    )
    mode = models.CharField(
        max_length=20,
        choices=Mode.choices,
        default=Mode.FIXED,
    )
    fixed_value = models.CharField(max_length=255, blank=True)
    minimum_value = models.FloatField(null=True, blank=True)
    maximum_value = models.FloatField(null=True, blank=True)
    step_value = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["field__name"]
        unique_together = [("profile", "field")]

    def __str__(self):
        return f"{self.profile.name}.{self.field.name} ({self.mode})"

    DATETIME_FORMAT_LABELS = {
        "iso": "ISO",
        "unix_seconds": "Unix Seconds",
        "unix_milliseconds": "Unix Milliseconds",
    }

    def config_display(self):
        """Human-readable summary for detail pages."""
        if self.field.data_type == Field.DataType.DATETIME:
            key = self.fixed_value or "iso"
            return self.DATETIME_FORMAT_LABELS.get(key, key)
        if self.mode == self.Mode.FIXED:
            return self.fixed_value if self.fixed_value != "" else "—"
        if self.mode == self.Mode.RANDOM:
            return f"{self.minimum_value} - {self.maximum_value}"
        if self.mode == self.Mode.INCREMENT:
            return (
                f"{self.minimum_value} - {self.maximum_value} "
                f"step {self.step_value}"
            )
        return "—"


class SimulationRun(models.Model):
    """Persisted status for a background Auto Send bound to a Profile."""

    class Status(models.TextChoices):
        STOPPED = "stopped", "Stopped"
        RUNNING = "running", "Running"
        ERROR = "error", "Error"

    profile = models.OneToOneField(
        Profile,
        on_delete=models.CASCADE,
        related_name="simulation",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.STOPPED,
    )
    interval_ms = models.PositiveIntegerField(default=1000)
    generator_snapshot = models.JSONField(default=list, blank=True)
    messages_sent = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.profile.name} ({self.status})"

    @property
    def is_running(self) -> bool:
        return self.status == self.Status.RUNNING
