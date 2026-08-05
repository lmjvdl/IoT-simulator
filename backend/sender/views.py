import json

from django.contrib import messages
from django.db.models import Count, Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.text import slugify
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)

from .forms import EndpointForm, FieldForm, ProfileForm, SchemaForm, SchemaImportForm
from .models import Endpoint, Field, FieldGeneratorConfig, Profile, Schema
from .utils.schema_export import schema_to_dict
from .utils.schema_import import (
    SchemaImportError,
    import_schema_from_dict,
    read_uploaded_json,
)
from .utils.schema_preview import schema_preview_context


class DashboardView(TemplateView):
    template_name = "dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["endpoint_count"] = Endpoint.objects.count()
        context["schema_count"] = Schema.objects.count()
        context["field_count"] = Field.objects.count()
        context["profile_count"] = Profile.objects.count()
        context["active_nav"] = "dashboard"
        return context


class EndpointListView(ListView):
    model = Endpoint
    template_name = "endpoints/list.html"
    context_object_name = "endpoints"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "endpoints"
        return context


class EndpointCreateView(CreateView):
    model = Endpoint
    form_class = EndpointForm
    template_name = "endpoints/form.html"
    success_url = reverse_lazy("endpoint_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "endpoints"
        context["page_title"] = "Create Endpoint"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Endpoint created successfully.")
        return super().form_valid(form)


class EndpointUpdateView(UpdateView):
    model = Endpoint
    form_class = EndpointForm
    template_name = "endpoints/form.html"
    success_url = reverse_lazy("endpoint_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "endpoints"
        context["page_title"] = "Edit Endpoint"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Endpoint updated successfully.")
        return super().form_valid(form)


class EndpointDeleteView(DeleteView):
    model = Endpoint
    template_name = "endpoints/confirm_delete.html"
    success_url = reverse_lazy("endpoint_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "endpoints"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Endpoint deleted successfully.")
        return super().form_valid(form)


class SchemaListView(ListView):
    model = Schema
    template_name = "schemas/list.html"
    context_object_name = "schemas"

    def get_queryset(self):
        return Schema.objects.annotate(field_count=Count("fields"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        return context


class SchemaCreateView(CreateView):
    model = Schema
    form_class = SchemaForm
    template_name = "schemas/form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["page_title"] = "Create Schema"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Schema created successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("schema_detail", kwargs={"pk": self.object.pk})


class SchemaUpdateView(UpdateView):
    model = Schema
    form_class = SchemaForm
    template_name = "schemas/form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["page_title"] = "Edit Schema"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Schema updated successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("schema_detail", kwargs={"pk": self.object.pk})


class SchemaDeleteView(DeleteView):
    model = Schema
    template_name = "schemas/confirm_delete.html"
    success_url = reverse_lazy("schema_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Schema deleted successfully.")
        return super().form_valid(form)


class SchemaDetailView(DetailView):
    model = Schema
    template_name = "schemas/detail.html"
    context_object_name = "schema"

    def get_queryset(self):
        return Schema.objects.prefetch_related(
            Prefetch("fields", queryset=Field.objects.order_by("name"))
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context.update(schema_preview_context(self.object))
        return context


class SchemaExportView(View):
    """Download a schema as portable JSON."""

    def get(self, request, pk):
        schema = get_object_or_404(
            Schema.objects.prefetch_related(
                Prefetch("fields", queryset=Field.objects.order_by("name")),
                "profiles__generator_configs",
            ),
            pk=pk,
        )
        payload = schema_to_dict(schema)
        body = json.dumps(payload, indent=2, ensure_ascii=False)
        filename = f"{slugify(schema.name) or 'schema'}.json"
        response = HttpResponse(body, content_type="application/json")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class SchemaImportView(FormView):
    """Upload portable schema JSON and create Schema + Fields."""

    template_name = "schemas/import.html"
    form_class = SchemaImportForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["page_title"] = "Import Schema"
        return context

    def form_valid(self, form):
        uploaded = form.cleaned_data["json_file"]
        filename = getattr(uploaded, "name", "") or "Imported Schema"
        default_name = filename.rsplit("/", 1)[-1]
        if default_name.lower().endswith(".json"):
            default_name = default_name[:-5]
        default_name = default_name.strip() or "Imported Schema"

        try:
            data = read_uploaded_json(uploaded)
            schema = import_schema_from_dict(data, default_name=default_name)
        except SchemaImportError as exc:
            for error in exc.errors:
                form.add_error(None, error)
            return self.form_invalid(form)

        messages.success(
            self.request,
            f'Schema "{schema.name}" imported successfully '
            f"({schema.fields.count()} field(s)).",
        )
        return redirect("schema_detail", pk=schema.pk)


class FieldCreateView(CreateView):
    model = Field
    form_class = FieldForm
    template_name = "schemas/field_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.schema = get_object_or_404(Schema, pk=kwargs["schema_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.instance.schema = self.schema
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["schema"] = self.schema
        context["page_title"] = "Add Field"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Field created successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("schema_detail", kwargs={"pk": self.schema.pk})


class FieldUpdateView(UpdateView):
    model = Field
    form_class = FieldForm
    template_name = "schemas/field_form.html"

    def get_queryset(self):
        return Field.objects.filter(schema_id=self.kwargs["schema_pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["schema"] = self.object.schema
        context["page_title"] = "Edit Field"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Field updated successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("schema_detail", kwargs={"pk": self.object.schema_id})


class FieldDeleteView(DeleteView):
    model = Field
    template_name = "schemas/field_confirm_delete.html"

    def get_queryset(self):
        return Field.objects.filter(schema_id=self.kwargs["schema_pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "schemas"
        context["schema"] = self.object.schema
        return context

    def form_valid(self, form):
        messages.success(self.request, "Field deleted successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("schema_detail", kwargs={"pk": self.object.schema_id})


def _serialize_profiles(profiles):
    """Embed profiles + generator configs for Payload Builder."""
    profiles_data = []
    for profile in profiles:
        profiles_data.append(
            {
                "id": profile.pk,
                "name": profile.name,
                "endpoint_id": profile.endpoint_id,
                "schema_id": profile.schema_id,
                "generators": [
                    {
                        "field_id": cfg.field_id,
                        "field_name": cfg.field.name,
                        "mode": cfg.mode,
                        "fixed_value": cfg.fixed_value,
                        "minimum_value": cfg.minimum_value,
                        "maximum_value": cfg.maximum_value,
                        "step_value": cfg.step_value,
                    }
                    for cfg in profile.generator_configs.all()
                ],
            }
        )
    return profiles_data


class ProfileListView(ListView):
    model = Profile
    template_name = "profiles/list.html"
    context_object_name = "profiles"

    def get_queryset(self):
        return Profile.objects.select_related("endpoint", "schema")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "profiles"
        return context


class ProfileCreateView(CreateView):
    model = Profile
    form_class = ProfileForm
    template_name = "profiles/form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "profiles"
        context["page_title"] = "Create Profile"
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        configs = form.cleaned_data.get("configs_json") or []
        if configs:
            FieldGeneratorConfig.objects.bulk_create(
                [
                    FieldGeneratorConfig(
                        profile=self.object,
                        field_id=item["field_id"],
                        mode=item["mode"],
                        fixed_value=item["fixed_value"],
                        minimum_value=item["minimum_value"],
                        maximum_value=item["maximum_value"],
                        step_value=item["step_value"],
                    )
                    for item in configs
                ]
            )
        messages.success(self.request, "Profile created successfully.")
        return response

    def get_success_url(self):
        return reverse("profile_detail", kwargs={"pk": self.object.pk})


class ProfileDetailView(DetailView):
    model = Profile
    template_name = "profiles/detail.html"
    context_object_name = "profile"

    def get_queryset(self):
        return Profile.objects.select_related("endpoint", "schema").prefetch_related(
            Prefetch(
                "generator_configs",
                queryset=FieldGeneratorConfig.objects.select_related("field").order_by(
                    "field__name"
                ),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "profiles"
        return context


class ProfileDeleteView(DeleteView):
    model = Profile
    template_name = "profiles/confirm_delete.html"
    success_url = reverse_lazy("profile_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "profiles"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Profile deleted successfully.")
        return super().form_valid(form)


class BuilderView(TemplateView):
    """Payload Builder: select endpoint/schema and generate JSON from a dynamic form."""

    template_name = "builder/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "builder"

        endpoints = Endpoint.objects.all()
        context["endpoints"] = endpoints
        # Embed URLs for browser WebSocket client (connect uses selected endpoint).
        context["endpoints_data"] = [
            {"id": endpoint.pk, "name": endpoint.name, "url": endpoint.url}
            for endpoint in endpoints
        ]

        schemas = Schema.objects.prefetch_related(
            Prefetch("fields", queryset=Field.objects.order_by("name"))
        )
        context["schemas"] = schemas

        # Embed field definitions for client-side form rendering (no page reload).
        schemas_data = []
        for schema in schemas:
            schemas_data.append(
                {
                    "id": schema.pk,
                    "name": schema.name,
                    "fields": [
                        {
                            "id": field.pk,
                            "name": field.name,
                            "path": field.path or "",
                            "data_type": field.data_type,
                            "min_value": field.min_value,
                            "max_value": field.max_value,
                            "required": field.required,
                        }
                        for field in schema.fields.all()
                    ],
                }
            )
        context["schemas_data"] = schemas_data

        profiles = Profile.objects.select_related("endpoint", "schema").prefetch_related(
            Prefetch(
                "generator_configs",
                queryset=FieldGeneratorConfig.objects.select_related("field"),
            )
        )
        context["profiles"] = profiles
        context["profiles_data"] = _serialize_profiles(profiles)
        return context
