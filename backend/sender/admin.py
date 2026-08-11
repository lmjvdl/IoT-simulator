from django.contrib import admin

from .models import (
    Endpoint,
    Field,
    FieldGeneratorConfig,
    Profile,
    Schema,
    SimulationRun,
)


@admin.register(Endpoint)
class EndpointAdmin(admin.ModelAdmin):
    list_display = ("name", "url", "created_at", "updated_at")
    search_fields = ("name", "url", "description")
    list_filter = ("created_at",)
    readonly_fields = ("created_at", "updated_at")


class FieldInline(admin.TabularInline):
    model = Field
    extra = 1
    fields = ("name", "path", "data_type", "min_value", "max_value", "required")


@admin.register(Schema)
class SchemaAdmin(admin.ModelAdmin):
    list_display = ("name", "field_count", "created_at", "updated_at")
    search_fields = ("name", "description")
    list_filter = ("created_at",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [FieldInline]

    @admin.display(description="Fields")
    def field_count(self, obj):
        return obj.fields.count()


@admin.register(Field)
class FieldAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "path",
        "schema",
        "data_type",
        "min_value",
        "max_value",
        "required",
        "created_at",
    )
    search_fields = ("name", "path", "schema__name")
    list_filter = ("data_type", "required", "schema")
    readonly_fields = ("created_at",)


class FieldGeneratorConfigInline(admin.TabularInline):
    model = FieldGeneratorConfig
    extra = 0
    fields = (
        "field",
        "mode",
        "fixed_value",
        "minimum_value",
        "maximum_value",
        "step_value",
    )
    autocomplete_fields = ("field",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "endpoint", "schema", "created_at", "updated_at")
    search_fields = ("name", "description", "endpoint__name", "schema__name")
    list_filter = ("endpoint", "schema", "created_at")
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("endpoint", "schema")
    inlines = [FieldGeneratorConfigInline]


@admin.register(FieldGeneratorConfig)
class FieldGeneratorConfigAdmin(admin.ModelAdmin):
    list_display = (
        "profile",
        "field",
        "mode",
        "fixed_value",
        "minimum_value",
        "maximum_value",
        "step_value",
    )
    search_fields = ("profile__name", "field__name")
    list_filter = ("mode", "profile", "field__schema")
    autocomplete_fields = ("profile", "field")


@admin.register(SimulationRun)
class SimulationRunAdmin(admin.ModelAdmin):
    list_display = (
        "profile",
        "status",
        "interval_ms",
        "messages_sent",
        "started_at",
        "stopped_at",
        "updated_at",
    )
    list_filter = ("status",)
    search_fields = ("profile__name", "last_error")
    readonly_fields = (
        "messages_sent",
        "last_error",
        "started_at",
        "stopped_at",
        "created_at",
        "updated_at",
        "generator_snapshot",
    )
