"""Background WebSocket simulation runner.

Simulations live in Django process memory so they keep sending after the
Builder page is closed. Stop them from profile cards or Builder Auto Send.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from typing import Any

from django.db import close_old_connections
from django.utils import timezone

logger = logging.getLogger("iot_simulator.simulation")

# Keep enough lines for a Builder session watching Auto Send.
_LOG_BUFFER_SIZE = 200
_PAYLOAD_PREVIEW_CHARS = 240


class SimulationWorker(threading.Thread):
    """One daemon thread per profile: connect, generate, send on an interval."""

    def __init__(
        self,
        *,
        profile_id: int,
        endpoint_url: str,
        interval_ms: int,
        snapshot: list[dict[str, Any]],
        field_rows: list[dict[str, Any]],
        on_stop,
    ) -> None:
        super().__init__(daemon=True, name=f"sim-profile-{profile_id}")
        self.profile_id = profile_id
        self.endpoint_url = endpoint_url
        self.interval_ms = max(1, int(interval_ms))
        self.snapshot = snapshot
        self.field_rows = field_rows
        self._on_stop = on_stop
        # Must not be named `_stop` — that shadows threading.Thread._stop().
        self._stop_event = threading.Event()
        self.messages_sent = 0
        self.last_error = ""
        self._log_lock = threading.Lock()
        self._log_seq = 0
        self._logs: deque[dict[str, Any]] = deque(maxlen=_LOG_BUFFER_SIZE)

    def request_stop(self) -> None:
        self._stop_event.set()

    def _append_log(
        self,
        text: str,
        *,
        kind: str = "info",
        payload: dict[str, Any] | None = None,
    ) -> None:
        with self._log_lock:
            self._log_seq += 1
            entry: dict[str, Any] = {
                "id": self._log_seq,
                "kind": kind,
                "text": text,
                "at": timezone.now().isoformat(),
            }
            if payload is not None:
                entry["payload"] = payload
            self._logs.append(entry)

    def activity_since(self, after_id: int = 0) -> dict[str, Any]:
        with self._log_lock:
            logs = [entry for entry in self._logs if entry["id"] > after_id]
            last_id = self._log_seq
        return {
            "messages_sent": self.messages_sent,
            "logs": logs,
            "last_log_id": last_id,
            "last_error": self.last_error,
        }

    def run(self) -> None:
        from sender.utils.payload_generator import (
            IncrementState,
            build_nested_object,
            generate_value,
            snapshot_item_to_config,
        )

        try:
            import websocket
        except ImportError:
            self.last_error = "websocket-client is not installed."
            logger.error(self.last_error)
            self._append_log(self.last_error, kind="error")
            self._finish(error=self.last_error)
            return

        create_connection = websocket.create_connection

        class _Field:
            __slots__ = (
                "pk",
                "name",
                "path",
                "data_type",
                "required",
                "min_value",
                "max_value",
            )

            def __init__(self, row: dict[str, Any]) -> None:
                self.pk = row["id"]
                self.name = row["name"]
                self.path = row.get("path") or ""
                self.data_type = row["data_type"]
                self.required = bool(row.get("required", True))
                self.min_value = row.get("min_value")
                self.max_value = row.get("max_value")

        fields = [_Field(row) for row in self.field_rows]
        increment_state = IncrementState()
        by_field_id = {
            int(item["field_id"]): item for item in self.snapshot if "field_id" in item
        }

        def build_payload() -> dict[str, Any]:
            pairs: list[dict[str, Any]] = []
            for field in fields:
                item = by_field_id.get(field.pk)
                if item is None:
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
                        mode, config = "fixed", {
                            "value": field.name if field.required else ""
                        }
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

        def preview_text(payload: dict[str, Any]) -> str:
            raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            if len(raw) > _PAYLOAD_PREVIEW_CHARS:
                return raw[:_PAYLOAD_PREVIEW_CHARS] + "…"
            return raw

        def preview_message(data: Any) -> str:
            if isinstance(data, bytes):
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    text = f"<binary {len(data)} bytes>"
            else:
                text = str(data)
            if len(text) > _PAYLOAD_PREVIEW_CHARS:
                return text[:_PAYLOAD_PREVIEW_CHARS] + "…"
            return text

        def recv_loop(sock) -> None:
            """Read inbound frames so Builder console can show recipient replies."""
            try:
                sock.settimeout(0.25)
            except Exception:  # noqa: BLE001
                pass

            while not self._stop_event.is_set():
                try:
                    data = sock.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                except websocket.WebSocketConnectionClosedException:
                    if not self._stop_event.is_set():
                        self._append_log(
                            "Connection closed by remote",
                            kind="error",
                        )
                        self._stop_event.set()
                    break
                except Exception as exc:  # noqa: BLE001
                    if not self._stop_event.is_set():
                        self._append_log(f"RECV FAIL  {exc}", kind="error")
                        self._stop_event.set()
                    break

                if data is None or data == "":
                    continue
                self._append_log(
                    f"MESSAGE  {preview_message(data)}",
                    kind="recv",
                )

        ws = None
        recv_thread = None
        try:
            self._append_log(f"Connecting to {self.endpoint_url}…")
            ws = create_connection(
                self.endpoint_url,
                timeout=10,
                enable_multithread=True,
            )
            self._append_log(
                f"Connected — sending every {self.interval_ms} ms",
                kind="info",
            )
            logger.info(
                "Simulation started profile=%s url=%s interval_ms=%s",
                self.profile_id,
                self.endpoint_url,
                self.interval_ms,
            )

            recv_thread = threading.Thread(
                target=recv_loop,
                args=(ws,),
                daemon=True,
                name=f"sim-recv-{self.profile_id}",
            )
            recv_thread.start()

            while not self._stop_event.is_set():
                try:
                    payload = build_payload()
                    ws.send(json.dumps(payload, ensure_ascii=False))
                    self.messages_sent += 1
                    self._append_log(
                        f"SENT #{self.messages_sent}  {preview_text(payload)}",
                        kind="sent",
                        payload=payload,
                    )
                    if self.messages_sent == 1 or self.messages_sent % 10 == 0:
                        self._touch_db()
                except Exception as exc:  # noqa: BLE001
                    self.last_error = str(exc)
                    logger.warning(
                        "Simulation send failed profile=%s: %s",
                        self.profile_id,
                        exc,
                    )
                    self._append_log(f"SEND FAIL  {exc}", kind="error")
                    self._finish(error=self.last_error)
                    return

                remaining = self.interval_ms / 1000.0
                while remaining > 0 and not self._stop_event.is_set():
                    slice_s = min(0.1, remaining)
                    time.sleep(slice_s)
                    remaining -= slice_s

            self._append_log("Stopped", kind="info")
            self._finish(error="")
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            logger.warning(
                "Simulation connection failed profile=%s: %s",
                self.profile_id,
                exc,
            )
            self._append_log(f"Connection failed: {exc}", kind="error")
            self._finish(error=self.last_error)
        finally:
            self._stop_event.set()
            if ws is not None:
                try:
                    ws.close()
                except Exception:  # noqa: BLE001
                    pass
            if recv_thread is not None and recv_thread.is_alive():
                recv_thread.join(timeout=2)

    def _touch_db(self) -> None:
        close_old_connections()
        try:
            from sender.models import SimulationRun

            SimulationRun.objects.filter(
                profile_id=self.profile_id,
                status=SimulationRun.Status.RUNNING,
            ).update(messages_sent=self.messages_sent)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to update SimulationRun counters")
        finally:
            close_old_connections()

    def _finish(self, *, error: str) -> None:
        close_old_connections()
        try:
            from sender.models import SimulationRun

            status = (
                SimulationRun.Status.ERROR
                if error
                else SimulationRun.Status.STOPPED
            )
            SimulationRun.objects.filter(profile_id=self.profile_id).update(
                status=status,
                stopped_at=timezone.now(),
                last_error=error or "",
                messages_sent=self.messages_sent,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to finalize SimulationRun")
        finally:
            close_old_connections()
            self._on_stop(self.profile_id)


class SimulationManager:
    """Process-wide registry of running SimulationWorker threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._workers: dict[int, SimulationWorker] = {}
        # Retain last activity after stop so Builder can flush remaining logs.
        self._last_activity: dict[int, dict[str, Any]] = {}

    def is_running(self, profile_id: int) -> bool:
        with self._lock:
            worker = self._workers.get(profile_id)
            return worker is not None and worker.is_alive()

    def get_activity(self, profile_id: int, after_id: int = 0) -> dict[str, Any]:
        with self._lock:
            worker = self._workers.get(profile_id)
            if worker is not None:
                activity = worker.activity_since(after_id)
                activity["is_alive"] = worker.is_alive()
                return activity
            cached = self._last_activity.get(profile_id)
            if cached is None:
                return {
                    "messages_sent": 0,
                    "logs": [],
                    "last_log_id": after_id,
                    "last_error": "",
                    "is_alive": False,
                }
            logs = [entry for entry in cached["logs"] if entry["id"] > after_id]
            return {
                "messages_sent": cached.get("messages_sent", 0),
                "logs": logs,
                "last_log_id": cached.get("last_log_id", after_id),
                "last_error": cached.get("last_error", ""),
                "is_alive": False,
            }

    def start(
        self,
        *,
        profile_id: int,
        endpoint_url: str,
        interval_ms: int,
        snapshot: list[dict[str, Any]],
        field_rows: list[dict[str, Any]],
    ) -> None:
        with self._lock:
            existing = self._workers.get(profile_id)
            if existing and existing.is_alive():
                raise RuntimeError("Simulation is already running for this profile.")

            self._last_activity.pop(profile_id, None)
            worker = SimulationWorker(
                profile_id=profile_id,
                endpoint_url=endpoint_url,
                interval_ms=interval_ms,
                snapshot=snapshot,
                field_rows=field_rows,
                on_stop=self._unregister,
            )
            self._workers[profile_id] = worker
            worker.start()

    def stop(self, profile_id: int, *, wait: bool = True) -> bool:
        with self._lock:
            worker = self._workers.get(profile_id)
        if worker is None:
            return False
        worker.request_stop()
        if wait:
            worker.join(timeout=5)
        return True

    def stop_all(self) -> None:
        with self._lock:
            ids = list(self._workers.keys())
        for profile_id in ids:
            self.stop(profile_id, wait=False)

    def _unregister(self, profile_id: int) -> None:
        with self._lock:
            worker = self._workers.pop(profile_id, None)
            if worker is not None:
                snapshot = worker.activity_since(0)
                snapshot["is_alive"] = False
                self._last_activity[profile_id] = snapshot


# Singleton used by views / app ready.
manager = SimulationManager()
