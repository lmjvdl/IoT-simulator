from django.urls import path

from . import views

urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("endpoints/", views.EndpointListView.as_view(), name="endpoint_list"),
    path("endpoints/new/", views.EndpointCreateView.as_view(), name="endpoint_create"),
    path(
        "endpoints/<int:pk>/edit/",
        views.EndpointUpdateView.as_view(),
        name="endpoint_edit",
    ),
    path(
        "endpoints/<int:pk>/delete/",
        views.EndpointDeleteView.as_view(),
        name="endpoint_delete",
    ),
    path("schemas/", views.SchemaListView.as_view(), name="schema_list"),
    path("schemas/new/", views.SchemaCreateView.as_view(), name="schema_create"),
    path("schemas/import/", views.SchemaImportView.as_view(), name="schema_import"),
    path("schemas/<int:pk>/", views.SchemaDetailView.as_view(), name="schema_detail"),
    path(
        "schemas/<int:pk>/edit/",
        views.SchemaUpdateView.as_view(),
        name="schema_edit",
    ),
    path(
        "schemas/<int:pk>/export/",
        views.SchemaExportView.as_view(),
        name="schema_export",
    ),
    path(
        "schemas/<int:pk>/delete/",
        views.SchemaDeleteView.as_view(),
        name="schema_delete",
    ),
    path(
        "schemas/<int:schema_pk>/fields/new/",
        views.FieldCreateView.as_view(),
        name="field_create",
    ),
    path(
        "schemas/<int:schema_pk>/fields/<int:pk>/edit/",
        views.FieldUpdateView.as_view(),
        name="field_edit",
    ),
    path(
        "schemas/<int:schema_pk>/fields/<int:pk>/delete/",
        views.FieldDeleteView.as_view(),
        name="field_delete",
    ),
    path("profiles/", views.ProfileListView.as_view(), name="profile_list"),
    path("profiles/create/", views.ProfileCreateView.as_view(), name="profile_create"),
    path("profiles/<int:pk>/", views.ProfileDetailView.as_view(), name="profile_detail"),
    path(
        "profiles/<int:pk>/edit/",
        views.ProfileUpdateView.as_view(),
        name="profile_edit",
    ),
    path(
        "profiles/<int:pk>/delete/",
        views.ProfileDeleteView.as_view(),
        name="profile_delete",
    ),
    path(
        "profiles/<int:pk>/simulate/start/",
        views.ProfileSimulationStartView.as_view(),
        name="profile_simulate_start",
    ),
    path(
        "profiles/<int:pk>/simulate/stop/",
        views.ProfileSimulationStopView.as_view(),
        name="profile_simulate_stop",
    ),
    path(
        "profiles/<int:pk>/simulate/status/",
        views.ProfileSimulationStatusView.as_view(),
        name="profile_simulate_status",
    ),
    path(
        "simulations/",
        views.SimulationStatusListView.as_view(),
        name="simulation_list",
    ),
    path("builder/", views.BuilderView.as_view(), name="builder"),
]
