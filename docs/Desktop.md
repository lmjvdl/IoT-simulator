# Desktop

IoT Simulator can run as a **Tauri v2** desktop app. Django remains the application; Tauri starts it, opens a native window, and stops it on exit.

```text
Tauri window  →  Django on 127.0.0.1:<port>  →  same UI / SQLite / Builder
```

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

cd desktop && npm install && cd ..
./scripts/dev.sh desktop
```

Or:

```bash
cd desktop
npm run dev
```

## Environment variables

| Variable | Purpose |
|----------|---------|
| `IOT_SIMULATOR_MODE` | `development` or `desktop` |
| `IOT_SIMULATOR_DESKTOP` | `1` forces desktop mode |
| `IOT_SIMULATOR_DATA_DIR` | Override data directory |
| `IOT_SIMULATOR_HOST` | Bind host (default `127.0.0.1`) |
| `IOT_SIMULATOR_PREFERRED_PORT` | Preferred port (desktop default `8765`) |
| `IOT_SIMULATOR_READY_FILE` | Ready-signal file path |
| `IOT_SIMULATOR_PYTHON` | Python binary for Tauri dev |
| `DJANGO_SECRET_KEY` | Optional secret override |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts |
| `DJANGO_DEBUG` | `0` / `1` |

## Desktop data directories

| OS | Path |
|----|------|
| macOS | `~/Library/Application Support/IoT Simulator/` |
| Windows | `%LOCALAPPDATA%\IoT Simulator\` |
| Linux | `~/.local/share/iot-simulator/` |

Typical contents: `db.sqlite3`, `secret_key.txt`, `logs/`, `staticfiles/`.

## Packaging

### Prerequisites

- Node.js 18+, Rust stable, Python 3.11+ (build machine)
- Windows MSI: build **on Windows** (VS C++ tools, WiX via Tauri)
- Linux AppImage + DEB: build **on Linux**

### Build

```bash
./scripts/build-backend.sh                 # PyInstaller → resources/
./scripts/build-desktop.sh windows         # MSI (on Windows)
./scripts/build-desktop.sh linux           # AppImage + DEB (on Linux)
```

Artifacts:

```text
desktop/src-tauri/target/release/bundle/
├── msi/
├── deb/
└── appimage/
```

PowerShell equivalents: `scripts/build-backend.ps1`, `scripts/build-desktop.ps1`.

## Startup / shutdown

1. Tauri shows a splash (`desktop/src`)
2. Spawns `desktop_server.py` (dev) or the frozen `iot-simulator-backend` binary
3. Backend migrates, collects static files, binds a free loopback port
4. Writes ready URL; Tauri navigates the webview
5. On exit, Tauri kills the backend process

## Troubleshooting

| Symptom | Check |
|---------|--------|
| Error dialog on launch | App `desktop.log` and `<DATA_DIR>/logs/` |
| Port busy | Backend picks another free port automatically |
| Missing styles | Vendor assets included in PyInstaller datas |
| Dev cannot find Python | Set `IOT_SIMULATOR_PYTHON` or create repo-root `.venv` |

More detail: [`desktop-architecture.md`](./desktop-architecture.md), [`desktop-build.md`](./desktop-build.md).
