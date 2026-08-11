# Getting Started

Get IoT Simulator running in a few minutes.

## Requirements

- Python 3.11 or newer
- `pip` and `venv`
- A modern browser (Chrome, Firefox, Edge, or Safari)
- Optional for desktop: Node.js 18+, Rust (`rustup`)

## Development install

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cd backend
python manage.py migrate
python manage.py runserver
```

Open the URL printed in the terminal (usually `http://127.0.0.1:8000/`).

Helper script:

```bash
./scripts/dev.sh runserver
```

## First workflow

1. **Create an endpoint** — e.g. name `Local Echo`, URL `ws://127.0.0.1:8765/`
2. **Import a schema** — Schemas → Import → choose [`examples/schemas/temperature-sensor.json`](../examples/schemas/temperature-sensor.json)
3. **Create a profile** — link the endpoint and schema (generator settings can come from the imported schema)
4. **Open Builder** — select the profile → **Connect** → **Generate** → **Send**
5. Optionally enable **Auto Send** with a 1000 ms interval, or use **Batch Send** to deliver many schemas in one run

## Desktop (optional)

```bash
cd desktop && npm install && cd ..
./scripts/dev.sh desktop
```

Tauri starts Django automatically and opens a native window. See [Desktop.md](./Desktop.md).

## Verify the install

```bash
./scripts/dev.sh test
# or: cd backend && python manage.py test
```

## Next steps

- [Builder.md](./Builder.md) — generate and send payloads
- [Schema.md](./Schema.md) — field types and nested paths
- [examples/](../examples/) — ready-made schemas and payloads
- [FAQ.md](./FAQ.md) — common questions
