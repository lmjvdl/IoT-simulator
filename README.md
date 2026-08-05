# IoT Simulator

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.x-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/lmjvdl/IoT-simulator?style=social)](https://github.com/lmjvdl/IoT-simulator/stargazers)
[![GitHub issues](https://img.shields.io/github/issues/lmjvdl/IoT-simulator)](https://github.com/lmjvdl/IoT-simulator/issues)
[![Last commit](https://img.shields.io/github/last-commit/lmjvdl/IoT-simulator)](https://github.com/lmjvdl/IoT-simulator/commits/main)

<p align="center">
  <img src="assets/logos/iot-simulator-logo.png" alt="IoT Simulator logo" width="96" />
</p>

**IoT Simulator** is a local-first **IoT Device Simulator / IoT Testing Tool** for developers.

Define WebSocket endpoints and typed JSON schemas, generate realistic nested payloads, and send them to backends and gateways under test — from the browser or a native desktop app.

## Description

Modern IoT backends expect continuous telemetry over WebSocket. Spinning up real devices is slow; hand-writing JSON is tedious. IoT Simulator fills that gap:

- Store named endpoints and reusable schemas in SQLite
- Build nested JSON from field paths and generators
- Connect from the browser’s native WebSocket API
- Save Profiles for repeatable test sessions
- Optionally run as a packaged Tauri desktop app (Windows MSI, Linux AppImage/DEB)

No cloud account. No multi-tenant auth. One developer, one machine.

## Features

- **WebSocket Client** — connect, disconnect, status badges, send, and message activity
- **Dynamic Payload Builder** — configure generators and preview JSON before send
- **Nested JSON** — dot-notation field paths (`sensors.temperature.value`)
- **Schema Management** — typed fields: number, integer, string, boolean, datetime
- **Payload Generator** — fixed, random, and increment modes
- **Auto Send** — interval-based generate + send
- **Profiles** — endpoint + schema + generator settings in one preset
- **Import / Export** — portable schema JSON
- **Dashboard** — workspace overview for endpoints, schemas, profiles, and fields
- **Desktop Support** — Tauri v2 shell with PyInstaller-frozen Django backend

## Screenshots

> Place real captures in `assets/screenshots/` (see that folder’s README). Links below are the intended paths.

| Dashboard | Builder |
|-----------|---------|
| ![Dashboard](assets/screenshots/dashboard.png) | ![Builder](assets/screenshots/builder.png) |

| Schema | Profile |
|--------|---------|
| ![Schema](assets/screenshots/schema.png) | ![Profile](assets/screenshots/profile.png) |

## Demo

Placeholder — a short GIF or Loom walkthrough can be linked here once recorded.

Suggested demo script:

1. Import `examples/schemas/temperature-sensor.json`
2. Create a local WebSocket endpoint
3. Create a Profile and open Builder
4. Connect → Generate → Send → enable Auto Send

## Architecture

```text
Browser / Tauri WebView
        │  HTTP (UI + CRUD)
        ▼
     Django + SQLite
        │
        └── configuration only

Browser WebSocket API  ──►  your IoT gateway / backend
```

Django persists configuration. The **browser owns the live WebSocket**. See [docs/Architecture.md](docs/Architecture.md).

## Technology Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.11+ |
| Framework | Django 5 |
| UI | Bootstrap 5 (vendored) + Django templates |
| Client | Vanilla JavaScript |
| Realtime | Browser WebSocket API |
| Database | SQLite |
| Desktop | Tauri v2 + Rust |
| Packaging | PyInstaller + Tauri bundles |

## Installation

### Development

```bash
git clone https://github.com/lmjvdl/IoT-simulator.git
cd IoT-simulator

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cd backend
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

### Desktop

```bash
# One-time
cd desktop && npm install && cd ..

# Dev shell (starts Django automatically)
./scripts/dev.sh desktop
```

Packaging:

```bash
./scripts/build-backend.sh
./scripts/build-desktop.sh windows   # MSI — build on Windows
./scripts/build-desktop.sh linux     # AppImage + DEB — build on Linux
```

Details: [docs/Desktop.md](docs/Desktop.md), [docs/GettingStarted.md](docs/GettingStarted.md).

## Quick Start

```bash
source .venv/bin/activate
cd backend && python manage.py runserver
```

Then:

1. **Endpoints** → create `ws://127.0.0.1:8765/` (or your gateway)
2. **Schemas → Import** → [`examples/schemas/temperature-sensor.json`](examples/schemas/temperature-sensor.json)
3. **Profiles** → link endpoint + schema
4. **Builder** → select profile → **Connect** → **Generate** → **Send**

## Configuration

| Variable | Purpose |
|----------|---------|
| `IOT_SIMULATOR_MODE` | `development` or `desktop` |
| `IOT_SIMULATOR_DESKTOP` | `1` forces desktop mode |
| `IOT_SIMULATOR_DATA_DIR` | Override data directory |
| `IOT_SIMULATOR_PREFERRED_PORT` | Preferred bind port |
| `DJANGO_SECRET_KEY` | Optional secret override |
| `DJANGO_DEBUG` | `0` / `1` |

Desktop data lives in the OS application support directory. See [docs/Desktop.md](docs/Desktop.md).

## Usage

### Create an endpoint

Name: `Staging Gateway`  
URL: `wss://iot-gateway.example.com/ws/ingest`

### Import a schema

Use **Schemas → Import** with any file from [`examples/schemas/`](examples/schemas/).

### Generate and send

In **Builder**, pick a profile or choose endpoint + schema, connect, then send once or start **Auto Send** (e.g. every `1000` ms).

## Example Schema

```json
{
  "schema": {
    "name": "TemperatureSensor",
    "description": "Industrial temperature probe telemetry."
  },
  "fields": [
    {
      "name": "temperature",
      "path": "sensors.temperature.value",
      "data_type": "number",
      "min_value": -40,
      "max_value": 125,
      "required": true,
      "generator": {
        "mode": "random",
        "minimum_value": 18,
        "maximum_value": 32
      }
    }
  ]
}
```

Full examples: [`examples/`](examples/).

## Example Payload

```json
{
  "device": { "id": "temp-probe-01" },
  "sensors": {
    "temperature": { "value": 24.7, "unit": "C" }
  },
  "meta": { "timestamp": "2026-08-05T12:00:00.000Z" }
}
```

## Roadmap

- [ ] MQTT transport (optional alongside WebSocket)
- [ ] Send history and replay
- [ ] Multi-connection Builder sessions
- [ ] Scenario / scripted message sequences
- [ ] Official screenshot set and demo video
- [ ] Signed desktop releases for macOS

## Future Features

- Device fleet simulation (many virtual devices)
- Template marketplace for common industrial payloads
- Lightweight mock WebSocket echo server bundled for demos
- Plugin hooks for custom generators

## Documentation

| Doc | Description |
|-----|-------------|
| [Getting Started](docs/GettingStarted.md) | Install and first workflow |
| [Architecture](docs/Architecture.md) | How the system fits together |
| [Builder](docs/Builder.md) | Payload generation and Auto Send |
| [Schema](docs/Schema.md) | Fields, paths, import/export |
| [Desktop](docs/Desktop.md) | Tauri development and packaging |
| [FAQ](docs/FAQ.md) | Common questions |
| [Developer Guide](docs/DeveloperGuide.md) | Contributing to the code |

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

MIT — see [LICENSE](LICENSE).

## Project layout

| Path | Role |
|------|------|
| `backend/` | Django application |
| `desktop/` | Tauri desktop shell |
| `scripts/` | Dev and build helpers |
| `docs/` | Documentation |
| `examples/` | Sample schemas, payloads, profiles |
| `assets/` | Logos, icons, screenshots |
