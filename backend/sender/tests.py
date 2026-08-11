import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from unittest.mock import MagicMock, patch

from sender.models import Endpoint, Field, FieldGeneratorConfig, Profile, Schema
from sender.utils.schema_export import schema_to_dict
from sender.utils.schema_import import (
    SchemaImportError,
    import_schema_from_dict,
    read_uploaded_json,
)


class SchemaExportTests(TestCase):
    def setUp(self):
        self.schema = Schema.objects.create(
            name="Boiler",
            description="Boiler sensors",
        )
        self.field = Field.objects.create(
            schema=self.schema,
            name="temperature",
            path="sensors.temperature.value",
            data_type=Field.DataType.NUMBER,
            min_value=0,
            max_value=100,
            required=True,
        )

    def test_schema_to_dict_creates_valid_structure(self):
        payload = schema_to_dict(self.schema)

        self.assertEqual(payload["schema"]["name"], "Boiler")
        self.assertEqual(payload["schema"]["description"], "Boiler sensors")
        self.assertEqual(len(payload["fields"]), 1)

        field = payload["fields"][0]
        self.assertEqual(field["name"], "temperature")
        self.assertEqual(field["path"], "sensors.temperature.value")
        self.assertEqual(field["data_type"], "number")
        self.assertEqual(field["min_value"], 0)
        self.assertEqual(field["max_value"], 100)
        self.assertTrue(field["required"])
        self.assertNotIn("generator", field)

    def test_schema_to_dict_includes_generator_from_profile(self):
        endpoint = Endpoint.objects.create(name="Local", url="ws://localhost:8000/ws/")
        profile = Profile.objects.create(
            name="Boiler Profile",
            endpoint=endpoint,
            schema=self.schema,
        )
        FieldGeneratorConfig.objects.create(
            profile=profile,
            field=self.field,
            mode=FieldGeneratorConfig.Mode.RANDOM,
            minimum_value=20,
            maximum_value=80,
        )

        payload = schema_to_dict(self.schema)
        generator = payload["fields"][0]["generator"]
        self.assertEqual(generator["mode"], "random")
        self.assertEqual(generator["minimum_value"], 20)
        self.assertEqual(generator["maximum_value"], 80)

    def test_export_view_returns_json_attachment(self):
        client = Client()
        response = client.get(reverse("schema_export", kwargs={"pk": self.schema.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("attachment", response["Content-Disposition"])

        payload = json.loads(response.content.decode("utf-8"))
        self.assertEqual(payload["schema"]["name"], "Boiler")
        self.assertEqual(payload["fields"][0]["name"], "temperature")


class SchemaImportTests(TestCase):
    def test_import_creates_schema_and_fields(self):
        data = {
            "schema": {"name": "Kiln", "description": "Kiln sensors"},
            "fields": [
                {
                    "name": "temperature",
                    "path": "sensors.temperature.value",
                    "data_type": "number",
                    "min_value": 0,
                    "max_value": 100,
                    "required": True,
                    "generator": {
                        "mode": "random",
                        "minimum_value": 20,
                        "maximum_value": 80,
                    },
                },
                {
                    "name": "status",
                    "path": "status",
                    "data_type": "string",
                    "required": False,
                },
            ],
        }

        schema = import_schema_from_dict(data)

        self.assertEqual(schema.name, "Kiln")
        self.assertEqual(schema.description, "Kiln sensors")
        self.assertEqual(schema.fields.count(), 2)

        temperature = schema.fields.get(name="temperature")
        self.assertEqual(temperature.path, "sensors.temperature.value")
        self.assertEqual(temperature.data_type, "number")
        self.assertEqual(temperature.min_value, 0)
        self.assertEqual(temperature.max_value, 100)
        self.assertTrue(temperature.required)

    def test_import_duplicate_name_gets_imported_suffix(self):
        Schema.objects.create(name="Boiler", description="")
        data = {
            "schema": {"name": "Boiler", "description": "copy"},
            "fields": [
                {
                    "name": "temp",
                    "path": "temp",
                    "data_type": "integer",
                    "required": True,
                }
            ],
        }

        schema = import_schema_from_dict(data)
        self.assertEqual(schema.name, "Boiler (Imported)")

    def test_invalid_json_fails(self):
        uploaded = SimpleUploadedFile(
            "bad.json",
            b"{not valid",
            content_type="application/json",
        )
        with self.assertRaises(SchemaImportError) as ctx:
            read_uploaded_json(uploaded)
        self.assertIn("Invalid JSON", str(ctx.exception))

    def test_unsupported_data_type_fails(self):
        data = {
            "schema": {"name": "Bad", "description": ""},
            "fields": [
                {
                    "name": "x",
                    "path": "x",
                    "data_type": "object",
                    "required": True,
                }
            ],
        }
        with self.assertRaises(SchemaImportError):
            import_schema_from_dict(data)

    def test_invalid_generator_mode_fails(self):
        data = {
            "schema": {"name": "BadGen", "description": ""},
            "fields": [
                {
                    "name": "x",
                    "path": "x",
                    "data_type": "number",
                    "required": True,
                    "generator": {"mode": "gaussian"},
                }
            ],
        }
        with self.assertRaises(SchemaImportError):
            import_schema_from_dict(data)

    def test_import_view_creates_schema(self):
        payload = {
            "schema": {"name": "FromView", "description": ""},
            "fields": [
                {
                    "name": "flag",
                    "path": "flag",
                    "data_type": "boolean",
                    "required": True,
                }
            ],
        }
        uploaded = SimpleUploadedFile(
            "schema.json",
            json.dumps(payload).encode("utf-8"),
            content_type="application/json",
        )

        client = Client()
        response = client.post(reverse("schema_import"), {"json_file": uploaded})

        self.assertEqual(response.status_code, 302)
        schema = Schema.objects.get(name="FromView")
        self.assertEqual(schema.fields.count(), 1)
        self.assertEqual(response.url, reverse("schema_detail", kwargs={"pk": schema.pk}))

    def test_import_infers_schema_from_sample_payload(self):
        sample = {
            "type": "data.ingest",
            "content": {
                "device": "dbb01",
                "time": 1722830000,
                "data": {
                    "demo_motor_current": 45.5,
                    "demo_mill_rpm": 210.0,
                    "demo_status": 1,
                },
            },
        }

        schema = import_schema_from_dict(sample, default_name="BathcBall")

        self.assertEqual(schema.name, "BathcBall")
        self.assertIn("Inferred", schema.description)

        paths = {field.path: field for field in schema.fields.all()}
        self.assertEqual(paths["type"].data_type, "string")
        self.assertEqual(paths["content.device"].data_type, "string")
        self.assertEqual(paths["content.time"].data_type, "datetime")
        self.assertEqual(paths["content.data.demo_motor_current"].data_type, "number")
        self.assertEqual(paths["content.data.demo_mill_rpm"].data_type, "number")
        self.assertEqual(paths["content.data.demo_status"].data_type, "integer")
        self.assertEqual(schema.fields.count(), 6)

    def test_import_detects_iso_and_timestamp_datetime_fields(self):
        sample = {
            "device": "dbb01",
            "timestamp": "2024-08-05T12:30:00Z",
            "created_at": "2024-08-05 12:30:00",
            "event_time": 1722830000000,
            "status": 1,
            "count": 1722830000,
        }

        schema = import_schema_from_dict(sample, default_name="TimeDetect")
        paths = {field.path: field for field in schema.fields.all()}

        self.assertEqual(paths["timestamp"].data_type, "datetime")
        self.assertEqual(paths["created_at"].data_type, "datetime")
        self.assertEqual(paths["event_time"].data_type, "datetime")
        self.assertEqual(paths["status"].data_type, "integer")
        # Large number without a time-like field name stays integer.
        self.assertEqual(paths["count"].data_type, "integer")
        self.assertEqual(paths["device"].data_type, "string")

    def test_import_view_accepts_sample_payload_filename(self):
        sample = {
            "type": "data.ingest",
            "content": {"device": "dbb01", "time": 1},
        }
        uploaded = SimpleUploadedFile(
            "BathcBall.json",
            json.dumps(sample).encode("utf-8"),
            content_type="application/json",
        )

        client = Client()
        response = client.post(reverse("schema_import"), {"json_file": uploaded})

        self.assertEqual(response.status_code, 302)
        schema = Schema.objects.get(name="BathcBall")
        self.assertEqual(schema.fields.count(), 3)


class SchemaPreviewTests(TestCase):
    def test_build_sample_payload_nests_by_path(self):
        from sender.utils.schema_preview import build_sample_payload, render_preview_html

        schema = Schema.objects.create(name="PreviewDemo", description="")
        Field.objects.create(
            schema=schema,
            name="device",
            path="content.device",
            data_type=Field.DataType.STRING,
        )
        Field.objects.create(
            schema=schema,
            name="current",
            path="content.data.current",
            data_type=Field.DataType.NUMBER,
            min_value=10,
            max_value=50,
        )
        Field.objects.create(
            schema=schema,
            name="status",
            path="content.data.status",
            data_type=Field.DataType.INTEGER,
        )

        payload = build_sample_payload(schema)
        self.assertEqual(payload["content"]["device"], "device")
        self.assertEqual(payload["content"]["data"]["current"], 30.0)
        self.assertEqual(payload["content"]["data"]["status"], 0)

        html_out = render_preview_html(payload)
        self.assertIn('data-json-path="content.device"', html_out)
        self.assertIn("json-string", html_out)
        self.assertIn("json-number", html_out)

    def test_detail_view_includes_preview(self):
        schema = Schema.objects.create(name="WithPreview", description="")
        Field.objects.create(
            schema=schema,
            name="flag",
            path="flag",
            data_type=Field.DataType.BOOLEAN,
        )

        client = Client()
        response = client.get(reverse("schema_detail", kwargs={"pk": schema.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Payload Preview")
        self.assertContains(response, "json-bool")
        self.assertContains(response, 'data-preview-path="flag"')


class ProfileUpdateTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.endpoint = Endpoint.objects.create(
            name="Local",
            url="ws://localhost:8000/ws/",
        )
        self.endpoint_b = Endpoint.objects.create(
            name="Staging",
            url="ws://staging.example/ws/",
        )
        self.schema = Schema.objects.create(name="Device", description="")
        self.schema_b = Schema.objects.create(name="Other", description="")
        self.field = Field.objects.create(
            schema=self.schema,
            name="temperature",
            path="temperature",
            data_type=Field.DataType.NUMBER,
            min_value=0,
            max_value=100,
            required=True,
        )
        self.profile = Profile.objects.create(
            name="Boiler Profile",
            description="Original",
            endpoint=self.endpoint,
            schema=self.schema,
        )
        FieldGeneratorConfig.objects.create(
            profile=self.profile,
            field=self.field,
            mode=FieldGeneratorConfig.Mode.FIXED,
            fixed_value="42",
        )

    def test_edit_form_renders(self):
        response = self.client.get(
            reverse("profile_edit", kwargs={"pk": self.profile.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Profile")
        self.assertContains(response, self.profile.name)

    def test_update_identity_preserves_generators(self):
        response = self.client.post(
            reverse("profile_edit", kwargs={"pk": self.profile.pk}),
            {
                "name": "Boiler Profile Renamed",
                "description": "Updated notes",
                "endpoint": self.endpoint_b.pk,
                "schema": self.schema.pk,
                "configs_json": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.name, "Boiler Profile Renamed")
        self.assertEqual(self.profile.description, "Updated notes")
        self.assertEqual(self.profile.endpoint_id, self.endpoint_b.pk)
        self.assertEqual(self.profile.generator_configs.count(), 1)
        self.assertEqual(
            self.profile.generator_configs.get().fixed_value,
            "42",
        )

    def test_update_replaces_generator_configs(self):
        configs = [
            {
                "field_id": self.field.pk,
                "mode": "random",
                "fixed_value": "",
                "minimum_value": 10,
                "maximum_value": 20,
                "step_value": None,
            }
        ]
        response = self.client.post(
            reverse("profile_edit", kwargs={"pk": self.profile.pk}),
            {
                "name": self.profile.name,
                "description": self.profile.description,
                "endpoint": self.endpoint.pk,
                "schema": self.schema.pk,
                "configs_json": json.dumps(configs),
            },
        )
        self.assertEqual(response.status_code, 302)
        cfg = self.profile.generator_configs.get()
        self.assertEqual(cfg.mode, FieldGeneratorConfig.Mode.RANDOM)
        self.assertEqual(cfg.minimum_value, 10)
        self.assertEqual(cfg.maximum_value, 20)

    def test_schema_change_clears_stale_generators(self):
        response = self.client.post(
            reverse("profile_edit", kwargs={"pk": self.profile.pk}),
            {
                "name": self.profile.name,
                "description": self.profile.description,
                "endpoint": self.endpoint.pk,
                "schema": self.schema_b.pk,
                "configs_json": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.schema_id, self.schema_b.pk)
        self.assertEqual(self.profile.generator_configs.count(), 0)

    def test_detail_and_list_include_edit_links(self):
        detail = self.client.get(
            reverse("profile_detail", kwargs={"pk": self.profile.pk})
        )
        listing = self.client.get(reverse("profile_list"))
        edit_url = reverse("profile_edit", kwargs={"pk": self.profile.pk})
        self.assertContains(detail, edit_url)
        self.assertContains(listing, edit_url)


class PayloadGeneratorTests(TestCase):
    def test_nested_payload_and_increment(self):
        from sender.utils.payload_generator import (
            IncrementState,
            build_payload_from_snapshot,
        )

        schema = Schema.objects.create(name="Gen", description="")
        field = Field.objects.create(
            schema=schema,
            name="temperature",
            path="sensors.temperature.value",
            data_type=Field.DataType.INTEGER,
            min_value=0,
            max_value=100,
            required=True,
        )
        snapshot = [
            {
                "field_id": field.pk,
                "mode": "increment",
                "fixed_value": "",
                "minimum_value": 10,
                "maximum_value": 12,
                "step_value": 1,
            }
        ]
        state = IncrementState()
        first = build_payload_from_snapshot([field], snapshot, state)
        second = build_payload_from_snapshot([field], snapshot, state)
        self.assertEqual(first["sensors"]["temperature"]["value"], 10)
        self.assertEqual(second["sensors"]["temperature"]["value"], 11)


class BackgroundSimulationApiTests(TransactionTestCase):
    def setUp(self):
        from sender.simulation import manager as simulation_manager

        self.manager = simulation_manager
        self.manager.stop_all()
        self.client = Client()
        self.endpoint = Endpoint.objects.create(
            name="Local",
            url="ws://127.0.0.1:9/does-not-exist",
        )
        self.schema = Schema.objects.create(name="Device", description="")
        self.field = Field.objects.create(
            schema=self.schema,
            name="temperature",
            path="temperature",
            data_type=Field.DataType.NUMBER,
            min_value=0,
            max_value=100,
            required=True,
        )
        self.profile = Profile.objects.create(
            name="Sim Profile",
            endpoint=self.endpoint,
            schema=self.schema,
        )
        FieldGeneratorConfig.objects.create(
            profile=self.profile,
            field=self.field,
            mode=FieldGeneratorConfig.Mode.FIXED,
            fixed_value="21.5",
        )

        self._fake_ws = MagicMock()
        # Default: no inbound frames (timeout), so recv thread idle-polls cleanly.
        from websocket import WebSocketTimeoutException

        self._fake_ws.recv.side_effect = WebSocketTimeoutException()
        self._ws_patcher = patch(
            "websocket.create_connection",
            return_value=self._fake_ws,
        )
        self._ws_patcher.start()

    def tearDown(self):
        self.manager.stop(self.profile.pk)
        self.manager.stop_all()
        self._ws_patcher.stop()

    def test_start_requires_positive_interval(self):
        response = self.client.post(
            reverse("profile_simulate_start", kwargs={"pk": self.profile.pk}),
            data=json.dumps({"interval_ms": 0}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_start_and_stop_updates_status(self):
        import time

        start = self.client.post(
            reverse("profile_simulate_start", kwargs={"pk": self.profile.pk}),
            data=json.dumps(
                {
                    "interval_ms": 5000,
                    "generators": [
                        {
                            "field_id": self.field.pk,
                            "mode": "fixed",
                            "fixed_value": "21.5",
                            "minimum_value": None,
                            "maximum_value": None,
                            "step_value": None,
                        }
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(start.status_code, 200, start.content)
        payload = start.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["is_running"])

        # Allow the worker thread to open the mocked socket.
        time.sleep(0.2)
        self.assertTrue(self.manager.is_running(self.profile.pk))

        status = self.client.get(
            reverse("profile_simulate_status", kwargs={"pk": self.profile.pk})
        )
        self.assertTrue(status.json()["is_running"])

        listing = self.client.get(reverse("profile_list"))
        self.assertContains(listing, "Stop")
        self.assertContains(listing, "Running")

        stop = self.client.post(
            reverse("profile_simulate_stop", kwargs={"pk": self.profile.pk}),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(stop.status_code, 200)
        self.assertFalse(stop.json()["is_running"])
        self.assertFalse(self.manager.is_running(self.profile.pk))

    def test_status_returns_live_logs(self):
        import time

        start = self.client.post(
            reverse("profile_simulate_start", kwargs={"pk": self.profile.pk}),
            data=json.dumps({"interval_ms": 200}),
            content_type="application/json",
        )
        self.assertEqual(start.status_code, 200)

        logs = []
        for _ in range(20):
            time.sleep(0.15)
            status = self.client.get(
                reverse("profile_simulate_status", kwargs={"pk": self.profile.pk})
                + "?after=0"
            )
            payload = status.json()
            self.assertTrue(payload["ok"])
            logs = payload.get("logs") or []
            if any(entry.get("kind") == "sent" for entry in logs):
                break

        self.assertTrue(
            any(entry.get("kind") == "sent" for entry in logs),
            f"Expected SENT logs, got: {logs}",
        )
        self.assertGreater(payload["messages_sent"], 0)

        # Incremental fetch should only return newer entries.
        last_id = payload["last_log_id"]
        time.sleep(0.35)
        status2 = self.client.get(
            reverse("profile_simulate_status", kwargs={"pk": self.profile.pk})
            + f"?after={last_id}"
        )
        newer = status2.json().get("logs") or []
        self.assertTrue(all(entry["id"] > last_id for entry in newer))

    def test_status_includes_recipient_messages(self):
        import time
        from websocket import WebSocketTimeoutException

        def recv_loop_side_effect():
            if not hasattr(recv_loop_side_effect, "done"):
                recv_loop_side_effect.done = False
            if not recv_loop_side_effect.done:
                recv_loop_side_effect.done = True
                return '{"ack":true,"id":1}'
            raise WebSocketTimeoutException()

        self._fake_ws.recv.side_effect = recv_loop_side_effect

        start = self.client.post(
            reverse("profile_simulate_start", kwargs={"pk": self.profile.pk}),
            data=json.dumps({"interval_ms": 500}),
            content_type="application/json",
        )
        self.assertEqual(start.status_code, 200)

        found = False
        for _ in range(20):
            time.sleep(0.1)
            status = self.client.get(
                reverse("profile_simulate_status", kwargs={"pk": self.profile.pk})
                + "?after=0"
            )
            logs = status.json().get("logs") or []
            if any(
                entry.get("kind") == "recv" and "MESSAGE" in (entry.get("text") or "")
                for entry in logs
            ):
                found = True
                break

        self.assertTrue(found, "Expected MESSAGE log from recipient reply")

    def test_duplicate_start_returns_conflict(self):
        import time

        url = reverse("profile_simulate_start", kwargs={"pk": self.profile.pk})
        first = self.client.post(
            url,
            data=json.dumps({"interval_ms": 5000}),
            content_type="application/json",
        )
        self.assertEqual(first.status_code, 200)
        time.sleep(0.2)
        second = self.client.post(
            url,
            data=json.dumps({"interval_ms": 5000}),
            content_type="application/json",
        )
        self.assertEqual(second.status_code, 409)

