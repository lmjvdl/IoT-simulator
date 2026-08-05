# Desktop Build Process

## Prerequisites

### All platforms

- Node.js 18+
- Rust stable (`rustup`)
- Python 3.11+ (build machine only; end users do not need Python)
- Project venv with `backend/requirements.txt` installed

### Windows (MSI)

- Visual Studio Build Tools (C++)
- WiX Toolset (used by Tauri for MSI)
- Build **on Windows** (cross-building MSI from macOS/Linux is not supported here)

### Linux (AppImage + DEB)

- Standard Tauri Linux dependencies (`webkit2gtk`, `librsvg`, etc.)
- Build **on Linux**

### macOS (development only)

You can run `tauri dev` and produce a macOS `.app` for local testing. Shipping targets requested for this project are Windows MSI and Linux AppImage/DEB.

## Development workflow

```bash
# From repo root
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

# Django-only development (unchanged)
cd backend
python manage.py runserver

# Or via helper
./scripts/dev.sh runserver

# Desktop shell (auto-starts Django)
./scripts/dev.sh desktop
# equivalent: cd desktop && npm install && npm run dev
```

Tests:

```bash
./scripts/dev.sh test
# or: cd backend && python manage.py test
```

## Release build — step by step

### 1. Freeze the Django backend

```bash
./scripts/build-backend.sh
```

This runs PyInstaller (`backend/iot_simulator_backend.spec`) and copies:

- `desktop/src-tauri/resources/iot-simulator-backend` (Unix)
- or `…/iot-simulator-backend.exe` (Windows)

### 2. Build the Tauri packages

**Windows MSI** (on a Windows machine):

```bash
./scripts/build-backend.sh
./scripts/build-desktop.sh windows
```

Or:

```bash
cd desktop
npm install
npm run build:windows
```

**Linux AppImage + DEB** (on a Linux machine):

```bash
./scripts/build-backend.sh
./scripts/build-desktop.sh linux
```

Or:

```bash
cd desktop
npm install
npm run build:linux
```

### 3. Find artifacts

```text
desktop/src-tauri/target/release/bundle/
├── msi/           # Windows installer
├── deb/           # Debian package
└── appimage/      # AppImage
```

## Manual Windows notes

```powershell
# PowerShell
cd backend
..\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean iot_simulator_backend.spec
copy dist\iot-simulator-backend.exe ..\desktop\src-tauri\resources\

cd ..\desktop
npm install
npm run build:windows
```

## What end users need

After installing the MSI / AppImage / DEB:

- No Python install
- No Django setup
- No browser
- Data persists in the OS application data directory across updates

## Troubleshooting

| Symptom | Check |
|---------|--------|
| Error dialog on launch | App log dir `desktop.log`, and `<DATA_DIR>/logs/` |
| Port busy | Backend auto-selects another free port |
| Missing UI styles | Ensure vendor assets were included in the PyInstaller `datas` |
| Dev shell can't find Python | Set `IOT_SIMULATOR_PYTHON` or create `.venv` at repo root |
