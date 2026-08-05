# IoT Simulator — Desktop Architecture

## Overview

The desktop application is a **Tauri v2 shell** around the existing Django IoT Simulator. Django remains the application. Tauri only:

1. Starts the local Django backend
2. Waits until it is ready on a free loopback port
3. Loads the UI in a native window
4. Stops Django when the window closes

Django does **not** know about Tauri. Desktop behaviour is activated only via environment variables or a frozen PyInstaller binary.

```text
+---------------------------+
|      Tauri Desktop        |
|  (window + process mgmt)  |
+---------------------------+
             |
             v
+---------------------------+
|   Django Backend          |
|   127.0.0.1:<dynamic>     |
+---------------------------+
             |
             v
     Existing Templates / JS / SQLite
```

## Repository layout

```text
IoT-simulator/
├── backend/                 # Django application (unchanged features)
│   ├── manage.py            # Development entry (python manage.py runserver)
│   ├── desktop_server.py    # Desktop entry (auto port, migrate, ready signal)
│   ├── config/settings.py   # Development + desktop mode via env
│   ├── sender/
│   ├── templates/
│   ├── static/              # App assets + vendored Bootstrap/fonts
│   └── iot_simulator_backend.spec
├── desktop/                 # Tauri v2 shell
│   ├── src/                 # Splash screen only
│   └── src-tauri/           # Rust lifecycle + packaging
├── scripts/                 # Dev / build helpers
├── docs/                    # Architecture + build docs
└── build/                   # Optional local build output
```

## Runtime modes

| Mode | How selected | Database / logs |
|------|----------------|-----------------|
| **development** | Default when running `manage.py` | `backend/db.sqlite3`, logs under `backend/logs/` |
| **desktop** | `IOT_SIMULATOR_DESKTOP=1`, `IOT_SIMULATOR_MODE=desktop`, or frozen binary | OS app data directory |

### Environment variables

| Variable | Purpose |
|----------|---------|
| `IOT_SIMULATOR_MODE` | `development` or `desktop` |
| `IOT_SIMULATOR_DESKTOP` | `1` forces desktop mode |
| `IOT_SIMULATOR_DATA_DIR` | Override data directory |
| `IOT_SIMULATOR_HOST` | Bind host (default `127.0.0.1`) |
| `IOT_SIMULATOR_PREFERRED_PORT` | Preferred port (desktop default `8765`, dev `8000`) |
| `IOT_SIMULATOR_READY_FILE` | File written with ready URL |
| `IOT_SIMULATOR_PYTHON` | Python used by Tauri in dev |
| `DJANGO_SECRET_KEY` | Optional override |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts |
| `DJANGO_DEBUG` | `0` / `1` |

### Desktop data directories

| OS | Path |
|----|------|
| macOS | `~/Library/Application Support/IoT Simulator/` |
| Windows | `%LOCALAPPDATA%\IoT Simulator\` |
| Linux | `~/.local/share/iot-simulator/` |

Contents typically include `db.sqlite3`, `secret_key.txt`, `logs/`, `staticfiles/`.

## Desktop startup

1. Tauri opens a splash window (`desktop/src`).
2. Rust spawns either:
   - **dev:** `.venv/bin/python backend/desktop_server.py`
   - **packaged:** `iot-simulator-backend` (PyInstaller) from app resources
3. `desktop_server.py`:
   - Sets desktop mode env
   - Picks a free port (preferred, else OS-assigned)
   - Runs `migrate` and `collectstatic`
   - Starts `runserver` on `127.0.0.1:<port>` with the reloader disabled (single process)
   - Writes ready URL to `IOT_SIMULATOR_READY_FILE` and prints `IOT_SIMULATOR_READY <url>`
4. Tauri polls the ready file / stdout.
5. Webview navigates to `http://127.0.0.1:<port>/`.

If Django fails to start, Tauri shows an error dialog and exits.

## Desktop shutdown

On `RunEvent::Exit`, Rust kills the backend child process and waits for it. The backend uses a single process (reloader off) so there are no orphan autoreloader children.

## Static files

Bootstrap, Bootstrap Icons, and IBM Plex fonts are vendored under `backend/static/vendor/` so the UI works offline inside the desktop webview. WhiteNoise serves collected static files in desktop mode.

## Logging

| Log | Location |
|-----|----------|
| Application | `<DATA_DIR>/logs/application.log` |
| Django | `<DATA_DIR>/logs/django.log` |
| Desktop (Tauri/stderr) | OS app log dir / `desktop.log` |

## Packaging overview

1. Freeze Django with PyInstaller → `iot-simulator-backend`
2. Copy binary into `desktop/src-tauri/resources/`
3. `tauri build` produces:
   - Windows: **MSI**
   - Linux: **AppImage** + **DEB**

See [desktop-build.md](./desktop-build.md) for commands.
