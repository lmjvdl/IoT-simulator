import json

from django.contrib import messages
from django.db.models import Count, Prefetch
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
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
from .models import Endpoint, Field, FieldGeneratorConfig, Profile, Schema, SimulationRun
from .simulation import manager as simulation_manager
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
                "description": profile.description,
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


def _replace_generator_configs(profile, configs):
    """Replace all FieldGeneratorConfig rows for a profile."""
    FieldGeneratorConfig.objects.filter(profile=profile).delete()
    if not configs:
        return
    FieldGeneratorConfig.objects.bulk_create(
        [
            FieldGeneratorConfig(
                profile=profile,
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


class ProfileListView(ListView):
    model = Profile
    template_name = "profiles/list.html"
    context_object_name = "profiles"

    def get_queryset(self):
        return Profile.objects.select_related("endpoint", "schema", "simulation")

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
        context["cancel_url"] = reverse("profile_list")
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        configs = form.cleaned_data.get("configs_json") or []
        if configs:
            _replace_generator_configs(self.object, configs)
        messages.success(self.request, "Profile created successfully.")
        return response

    def get_success_url(self):
        return reverse("profile_detail", kwargs={"pk": self.object.pk})


class ProfileUpdateView(UpdateView):
    model = Profile
    form_class = ProfileForm
    template_name = "profiles/form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "profiles"
        context["page_title"] = "Edit Profile"
        context["cancel_url"] = reverse(
            "profile_detail", kwargs={"pk": self.object.pk}
        )
        return context

    def form_valid(self, form):
        # ModelForm._post_clean already mutates form.instance in memory; read DB.
        old_schema_id = (
            Profile.objects.filter(pk=form.instance.pk)
            .values_list("schema_id", flat=True)
            .get()
        )
        response = super().form_valid(form)
        configs = form.cleaned_data.get("configs_json") or []
        if configs:
            _replace_generator_configs(self.object, configs)
        elif self.object.schema_id != old_schema_id:
            # Drop generator rows that belong to the previous schema.
            FieldGeneratorConfig.objects.filter(profile=self.object).delete()
        messages.success(self.request, "Profile updated successfully.")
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
        from .simulation import manager as simulation_manager

        simulation_manager.stop(self.object.pk)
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

        running = SimulationRun.objects.filter(
            status=SimulationRun.Status.RUNNING
        ).select_related("profile")
        context["simulations_data"] = [
            {
                "profile_id": run.profile_id,
                "status": run.status,
                "interval_ms": run.interval_ms,
                "messages_sent": run.messages_sent,
            }
            for run in running
            if simulation_manager.is_running(run.profile_id)
        ]
        return context


def _simulation_status_payload(profile: Profile, *, after_log_id: int = 0) -> dict:
    run = SimulationRun.objects.filter(profile=profile).first()
    alive = simulation_manager.is_running(profile.pk)
    activity = simulation_manager.get_activity(profile.pk, after_id=after_log_id)

    if run is None:
        return {
            "profile_id": profile.pk,
            "status": SimulationRun.Status.STOPPED,
            "interval_ms": None,
            "messages_sent": activity.get("messages_sent", 0),
            "last_error": activity.get("last_error", ""),
            "is_running": False,
            "logs": activity.get("logs", []),
            "last_log_id": activity.get("last_log_id", after_log_id),
        }

    status = run.status
    if status == SimulationRun.Status.RUNNING and not alive:
        run.status = SimulationRun.Status.STOPPED
        run.stopped_at = timezone.now()
        run.save(update_fields=["status", "stopped_at", "updated_at"])
        status = SimulationRun.Status.STOPPED

    messages_sent = activity.get("messages_sent")
    if messages_sent is None or (not alive and messages_sent == 0):
        messages_sent = run.messages_sent

    return {
        "profile_id": profile.pk,
        "status": status,
        "interval_ms": run.interval_ms,
        "messages_sent": messages_sent,
        "last_error": activity.get("last_error") or run.last_error,
        "is_running": status == SimulationRun.Status.RUNNING and alive,
        "logs": activity.get("logs", []),
        "last_log_id": activity.get("last_log_id", after_log_id),
    }


def _normalize_generator_snapshot(raw) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("generators must be a list.")

    snapshot = []
    for item in raw:
        if not isinstance(item, dict) or "field_id" not in item:
            raise ValueError("Each generator item needs a field_id.")
        snapshot.append(
            {
                "field_id": int(item["field_id"]),
                "mode": item.get("mode") or FieldGeneratorConfig.Mode.FIXED,
                "fixed_value": (
                    ""
                    if item.get("fixed_value") is None
                    else str(item.get("fixed_value"))
                ),
                "minimum_value": item.get("minimum_value"),
                "maximum_value": item.get("maximum_value"),
                "step_value": item.get("step_value"),
            }
        )
    return snapshot


def _snapshot_from_profile(profile: Profile) -> list[dict]:
    return [
        {
            "field_id": cfg.field_id,
            "mode": cfg.mode,
            "fixed_value": cfg.fixed_value,
            "minimum_value": cfg.minimum_value,
            "maximum_value": cfg.maximum_value,
            "step_value": cfg.step_value,
        }
        for cfg in profile.generator_configs.all()
    ]


class ProfileSimulationStartView(View):
    """Start a background Auto Send for a profile (survives leaving Builder)."""

    def post(self, request, pk):
        profile = get_object_or_404(
            Profile.objects.select_related("endpoint", "schema").prefetch_related(
                Prefetch(
                    "generator_configs",
                    queryset=FieldGeneratorConfig.objects.select_related("field"),
                ),
                Prefetch(
                    "schema__fields",
                    queryset=Field.objects.order_by("name"),
                ),
            ),
            pk=pk,
        )

        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"ok": False, "error": "Invalid JSON body."}, status=400)

        try:
            interval_ms = int(body.get("interval_ms", 1000))
        except (TypeError, ValueError):
            return JsonResponse(
                {"ok": False, "error": "interval_ms must be a positive integer."},
                status=400,
            )
        if interval_ms <= 0:
            return JsonResponse(
                {"ok": False, "error": "interval_ms must be greater than zero."},
                status=400,
            )

        try:
            if "generators" in body:
                snapshot = _normalize_generator_snapshot(body.get("generators"))
            else:
                snapshot = _snapshot_from_profile(profile)
        except ValueError as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)

        fields = list(profile.schema.fields.all())
        if not fields:
            return JsonResponse(
                {"ok": False, "error": "Profile schema has no fields."},
                status=400,
            )

        if simulation_manager.is_running(profile.pk):
            return JsonResponse(
                {
                    "ok": False,
                    "error": "Simulation is already running for this profile.",
                },
                status=409,
            )

        field_rows = [
            {
                "id": field.pk,
                "name": field.name,
                "path": field.path or "",
                "data_type": field.data_type,
                "required": field.required,
                "min_value": field.min_value,
                "max_value": field.max_value,
            }
            for field in fields
        ]

        run, _created = SimulationRun.objects.get_or_create(profile=profile)
        run.status = SimulationRun.Status.RUNNING
        run.interval_ms = interval_ms
        run.generator_snapshot = snapshot
        run.messages_sent = 0
        run.last_error = ""
        run.started_at = timezone.now()
        run.stopped_at = None
        run.save()

        try:
            simulation_manager.start(
                profile_id=profile.pk,
                endpoint_url=profile.endpoint.url,
                interval_ms=interval_ms,
                snapshot=snapshot,
                field_rows=field_rows,
            )
        except Exception as exc:  # noqa: BLE001
            run.status = SimulationRun.Status.ERROR
            run.last_error = str(exc)
            run.stopped_at = timezone.now()
            run.save(
                update_fields=[
                    "status",
                    "last_error",
                    "stopped_at",
                    "updated_at",
                ]
            )
            return JsonResponse({"ok": False, "error": str(exc)}, status=500)

        # Reload related simulation for payload
        profile = Profile.objects.select_related("simulation").get(pk=profile.pk)
        return JsonResponse({"ok": True, **_simulation_status_payload(profile)})


class ProfileSimulationStopView(View):
    """Stop a background simulation for a profile."""

    def post(self, request, pk):
        profile = get_object_or_404(Profile, pk=pk)
        was_running = simulation_manager.is_running(profile.pk)
        simulation_manager.stop(profile.pk)

        run = SimulationRun.objects.filter(profile=profile).first()
        if run and run.status == SimulationRun.Status.RUNNING:
            run.status = SimulationRun.Status.STOPPED
            run.stopped_at = timezone.now()
            run.save(update_fields=["status", "stopped_at", "updated_at"])

        profile = Profile.objects.select_related("simulation").get(pk=profile.pk)
        payload = _simulation_status_payload(profile)
        payload["ok"] = True
        payload["was_running"] = was_running
        return JsonResponse(payload)


class ProfileSimulationStatusView(View):
    """Return current background simulation status for a profile."""

    def get(self, request, pk):
        profile = get_object_or_404(
            Profile.objects.select_related("simulation"), pk=pk
        )
        try:
            after_log_id = int(request.GET.get("after", "0"))
        except (TypeError, ValueError):
            after_log_id = 0
        if after_log_id < 0:
            after_log_id = 0
        return JsonResponse(
            {"ok": True, **_simulation_status_payload(profile, after_log_id=after_log_id)}
        )


class SimulationStatusListView(View):
    """List all currently running background simulations."""

    def get(self, request):
        runs = SimulationRun.objects.filter(
            status=SimulationRun.Status.RUNNING
        ).select_related("profile")
        items = []
        for run in runs:
            if not simulation_manager.is_running(run.profile_id):
                run.status = SimulationRun.Status.STOPPED
                run.stopped_at = timezone.now()
                run.save(update_fields=["status", "stopped_at", "updated_at"])
                continue
            items.append(
                {
                    "profile_id": run.profile_id,
                    "profile_name": run.profile.name,
                    "status": run.status,
                    "interval_ms": run.interval_ms,
                    "messages_sent": run.messages_sent,
                }
            )
        return JsonResponse({"ok": True, "simulations": items})
