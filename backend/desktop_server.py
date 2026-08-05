#!/usr/bin/env python
"""
Desktop entry point for the IoT Simulator backend.

Starts Django on a free loopback port, runs migrations, and prints a ready
marker that the Tauri shell can parse. Does not depend on Tauri APIs.
"""

from __future__ import annotations

import argparse
import atexit
import logging
import os
import signal
import socket
import sys
import time
from pathlib import Path


def _prepare_environment() -> Path:
    """Ensure project root is on sys.path and desktop mode is enabled."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parent

    if str(base) not in sys.path:
        sys.path.insert(0, str(base))

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    os.environ.setdefault("IOT_SIMULATOR_DESKTOP", "1")
    os.environ.setdefault("IOT_SIMULATOR_MODE", "desktop")
    return base


def find_free_port(host: str, preferred: int) -> int:
    """Return preferred port if free, otherwise any available ephemeral port."""
    # Try preferred first.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, preferred))
            return preferred
        except OSError:
            pass

    # Ask the OS for a free port.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def wait_until_ready(host: str, port: int, timeout: float = 30.0) -> bool:
    """Poll TCP until Django accepts connections."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.15)
    return False


def main(argv: list[str] | None = None) -> int:
    _prepare_environment()

    parser = argparse.ArgumentParser(description="IoT Simulator desktop backend")
    parser.add_argument(
        "--host",
        default=os.environ.get("IOT_SIMULATOR_HOST", "127.0.0.1"),
        help="Bind address (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("IOT_SIMULATOR_PREFERRED_PORT", "8765")),
        help="Preferred port; a free port is chosen if busy",
    )
    parser.add_argument(
        "--skip-migrate",
        action="store_true",
        help="Skip automatic migrations (not recommended)",
    )
    args = parser.parse_args(argv)

    import django
    from django.core.management import call_command

    django.setup()

    from django.conf import settings

    logger = logging.getLogger("iot_simulator.desktop")
    host = args.host
    port = find_free_port(host, args.port)

    if port != args.port:
        logger.warning("Preferred port %s is busy; using %s", args.port, port)

    if not args.skip_migrate:
        logger.info("Running migrations…")
        call_command("migrate", interactive=False, verbosity=1)

    # Collect static into DATA_DIR so WhiteNoise can serve in packaged builds.
    try:
        call_command("collectstatic", interactive=False, verbosity=0, clear=False)
    except Exception as exc:  # noqa: BLE001 — desktop must still start
        logger.warning("collectstatic skipped: %s", exc)

    addr = f"{host}:{port}"
    ready_url = f"http://{host}:{port}/"
    ready_file = os.environ.get("IOT_SIMULATOR_READY_FILE", "").strip()

    def _announce_ready() -> None:
        if wait_until_ready(host, port):
            # Marker line parsed by the Tauri shell — keep format stable.
            print(f"IOT_SIMULATOR_READY {ready_url}", flush=True)
            if ready_file:
                Path(ready_file).write_text(ready_url, encoding="utf-8")
            logger.info("Backend ready at %s", ready_url)
        else:
            print("IOT_SIMULATOR_ERROR Backend failed to become ready", flush=True)
            logger.error("Backend failed to become ready on %s", addr)

    # runserver blocks; announce from a short-lived background check after start.
    import threading

    announcer = threading.Thread(target=_announce_ready, daemon=True)
    announcer.start()

    def _shutdown(*_args) -> None:
        logger.info("Shutting down desktop backend…")
        # Django's runserver exits on SystemExit / KeyboardInterrupt.
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    if hasattr(signal, "SIGINT"):
        signal.signal(signal.SIGINT, _shutdown)

    atexit.register(lambda: logger.info("Desktop backend exited"))

    logger.info("Starting Django on %s (mode=%s)", addr, settings.MODE)
    # use_reloader=False keeps a single process so Tauri can manage lifecycle cleanly.
    call_command(
        "runserver",
        addr,
        use_reloader=False,
        use_static_handler=True,
        verbosity=1,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
