# Developer Guide

Guide for contributors working on the codebase.

## Repository layout

```text
IoT-simulator/
├── backend/                 # Django application
│   ├── config/              # Settings, URLs, WSGI/ASGI
│   ├── sender/              # App: models, views, forms, utils, tests
│   ├── static/              # CSS, JS, images, vendored Bootstrap
│   ├── templates/           # Django templates
│   ├── desktop_server.py    # Desktop entrypoint
│   └── manage.py
├── desktop/                 # Tauri v2 shell
│   ├── src/                 # Splash UI
│   └── src-tauri/           # Rust lifecycle + packaging
├── scripts/                 # Dev and build helpers
├── docs/                    # Documentation
├── examples/                # Sample schemas, payloads, profiles
├── assets/                  # Logos, icons, screenshot placeholders
└── .github/                 # Issue / PR templates
```

## Local development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && python manage.py migrate && python manage.py runserver
```

Run tests:

```bash
cd backend && python manage.py test
# or ./scripts/dev.sh test
```

Desktop shell:

```bash
./scripts/dev.sh desktop
```

## Coding guidelines

- Prefer small, readable Django views and forms over new frameworks
- Keep WebSocket logic in `backend/static/js/` (browser-owned)
- Match existing template / CSS patterns in `backend/templates/` and `style.css`
- Add or update tests in `backend/sender/tests.py` for model and import/export behavior
- Do not commit `.venv/`, `node_modules/`, `target/`, SQLite DB files, or logs

## Key modules

| Path | Responsibility |
|------|----------------|
| `sender/models.py` | Endpoint, Schema, Field, Profile, FieldGeneratorConfig |
| `sender/views.py` | CRUD + Builder page |
| `sender/utils/schema_export.py` | Portable schema JSON |
| `sender/utils/schema_import.py` | Import validation and persistence |
| `static/js/builder.js` | Builder UI orchestration |
| `static/js/batchsend.js` | Multi-schema batch send |
| `static/js/generator.js` | Value generation |
| `static/js/websocket.js` | Connect / send / status |
| `static/js/autosend.js` | Interval sender |
| `static/js/jsonbuilder.js` | Nested path → object |
| `desktop_server.py` | Desktop bind, migrate, ready signal |

## Adding a feature

1. Discuss non-trivial changes in a GitHub issue first
2. Keep scope focused; avoid unrelated refactors
3. Update docs under `docs/` when behavior changes
4. Add an entry under `[Unreleased]` in `CHANGELOG.md`
5. Open a PR using the pull request template

## Versioning

- Version file: [`VERSION`](../VERSION)
- Desktop package version: `desktop/package.json`
- Releases follow SemVer tags (`v1.0.0`)

## Security notes

- Treat the app as a **local developer tool**
- Do not expose `runserver` on public interfaces without hardening
- Report vulnerabilities privately per [SECURITY.md](../SECURITY.md)

## Further reading

- [Architecture.md](./Architecture.md)
- [Desktop.md](./Desktop.md)
- [CONTRIBUTING.md](../CONTRIBUTING.md)
