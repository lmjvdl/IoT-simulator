# Architecture

IoT Simulator is a **local-first IoT device simulator and testing tool**. It helps developers connect to WebSocket servers and send realistic JSON payloads while testing backends, gateways, and dashboards.

## High-level design

```text
┌─────────────────────────────────────────────┐
│  Browser / Tauri WebView                    │
│  • Dashboard, CRUD forms                    │
│  • Payload Builder (Vanilla JS)             │
│  • Native WebSocket API (connect / send)    │
└──────────────────┬──────────────────────────┘
                   │ HTTP (pages + forms)
                   ▼
┌─────────────────────────────────────────────┐
│  Django (CRUD + static hosting)             │
│  • Endpoints, Schemas, Fields, Profiles     │
│  • Import / export                          │
│  • SQLite persistence                       │
└─────────────────────────────────────────────┘
                   │
                   ▼
              SQLite database
```

**Important:** Interactive Builder traffic (Connect / Send / Batch) still uses the browser WebSocket. **Auto Send** runs as a Django background thread so it survives leaving the Builder page; stop it from Builder or the Profiles card.

## Components

| Component | Role |
|-----------|------|
| **Dashboard** | Counts and shortcuts for endpoints, schemas, profiles |
| **Endpoints** | Named `ws://` / `wss://` destinations |
| **Schemas + Fields** | Typed payload definitions with optional nested paths |
| **Profiles** | Saved combinations of endpoint + schema + generator settings |
| **Builder** | Connect, generate, preview, send, auto-send, and batch multi-schema send |
| **Desktop shell** | Optional Tauri v2 wrapper that starts Django locally |

## Data model

```text
Endpoint ─┐
          ├── Profile ── FieldGeneratorConfig ── Field
Schema ───┘                                      │
                                                 └── belongs to Schema
```

- **Endpoint** — name, URL, optional description
- **Schema** — name, description, collection of **Field** rows
- **Field** — name, `path` (dot notation for nested JSON), data type, min/max, required
- **Profile** — links one endpoint and one schema
- **FieldGeneratorConfig** — per-field fixed / random / increment settings for a profile

### Supported field types

| Type | Notes |
|------|-------|
| `number` | Float; optional min/max |
| `integer` | Whole numbers; optional min/max |
| `string` | Free text |
| `boolean` | True / false |
| `datetime` | ISO, Unix seconds, or Unix milliseconds |

### Nested JSON

Field `path` uses dot notation. Example:

| Field name | Path | Result shape |
|------------|------|--------------|
| `temperature` | `sensors.temperature.value` | `{ "sensors": { "temperature": { "value": … } } }` |

If `path` is blank, the field `name` is used as a top-level key.

## Request / send flow

1. User opens **Builder** and selects a profile (or endpoint + schema).
2. Generator UI loads per-field modes from the profile.
3. User clicks **Connect** → browser opens `WebSocket(endpoint.url)`.
4. **Generate** builds nested JSON from current generator rules.
5. **Send** transmits `JSON.stringify(payload)` over the open socket.
6. **Auto Send** repeats generate + send on an interval.
7. **Batch Send** generates one payload per selected schema and sends them sequentially to the same connection.

Django only serves configuration; it never sees the outbound payload at send time.

## Runtime modes

| Mode | Entry | Data location |
|------|-------|---------------|
| **Development** | `python manage.py runserver` | `backend/db.sqlite3` |
| **Desktop** | Tauri → `desktop_server.py` or PyInstaller binary | OS app data directory |

See [Desktop.md](./Desktop.md) for packaging and environment variables.

## Technology stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.11+ |
| Web framework | Django 5 |
| UI | Django templates + Bootstrap 5 (vendored) |
| Client logic | Vanilla JavaScript |
| WebSocket | Browser / webview `WebSocket` API |
| Database | SQLite |
| Desktop | Tauri v2 + Rust |
| Backend freeze | PyInstaller |

## Design principles

1. **Local-first** — no cloud account, no multi-tenant auth
2. **Simple stack** — no React, Channels, Redis, or MQTT in the core path
3. **Browser owns the socket** — Django is CRUD + page host only
4. **Profiles over repetition** — save generator setups once, reuse in Builder
5. **Desktop optional** — same Django app in the browser or a native window

## Related docs

- [GettingStarted.md](./GettingStarted.md)
- [Builder.md](./Builder.md)
- [Schema.md](./Schema.md)
- [Desktop.md](./Desktop.md)
- [DeveloperGuide.md](./DeveloperGuide.md)
- [desktop-architecture.md](./desktop-architecture.md)
- [desktop-build.md](./desktop-build.md)
