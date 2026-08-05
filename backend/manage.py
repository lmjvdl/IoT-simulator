#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import socket
import sys
from pathlib import Path


def _ensure_path() -> None:
    base = Path(__file__).resolve().parent
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def _find_free_port(host: str, preferred: int, scan_limit: int = 50) -> int:
    """Prefer ``preferred``, then scan upward, then ask the OS."""
    for port in range(preferred, preferred + scan_limit):
        if not _port_in_use(host, port):
            return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _maybe_pick_runserver_port(argv: list[str]) -> list[str]:
    """If runserver has no addrport, pick a free port automatically."""
    if len(argv) < 2 or argv[1] != "runserver":
        return argv

    # An explicit addr/port (e.g. 8002 or 0.0.0.0:8000) was already provided.
    for arg in argv[2:]:
        if not arg.startswith("-"):
            return argv

    host = os.environ.get("IOT_SIMULATOR_HOST", "127.0.0.1")
    preferred = int(os.environ.get("IOT_SIMULATOR_PREFERRED_PORT", "8000"))
    port = _find_free_port(host, preferred)

    if port != preferred and os.environ.get("RUN_MAIN") != "true":
        print(
            f"Port {preferred} is in use; using {port}.",
            file=sys.stderr,
        )
    return argv[:2] + [f"{host}:{port}"] + argv[2:]


def main():
    """Run administrative tasks."""
    _ensure_path()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(_maybe_pick_runserver_port(sys.argv))


if __name__ == "__main__":
    main()
