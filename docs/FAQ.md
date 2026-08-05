# FAQ

## What is IoT Simulator?

A local-first **IoT device simulator / IoT testing tool**. You define schemas, generate JSON payloads, and send them over WebSocket to backends and gateways under test.

## Does it require the cloud or an account?

No. Everything runs on your machine with SQLite. There is no authentication or multi-tenant SaaS layer.

## Does Django open the WebSocket?

No. The browser (or Tauri webview) opens the connection with the native `WebSocket` API. Django stores configuration and serves the UI.

## Which protocols are supported?

WebSocket URLs: `ws://` and `wss://`. MQTT and HTTP polling are not part of the core tool today.

## Can I send nested JSON?

Yes. Set each field’s **path** with dot notation (for example `sensors.temperature.value`). See [Schema.md](./Schema.md).

## What is a Profile?

A saved testing setup: one endpoint + one schema + per-field generator settings. Profiles make Builder sessions repeatable.

## How do I import example schemas?

Use **Schemas → Import** and pick a file from [`examples/schemas/`](../examples/schemas/).

## Where is my desktop data stored?

See the OS paths in [Desktop.md](./Desktop.md). Development mode uses `backend/db.sqlite3`.

## Can I package a desktop installer?

Yes. PyInstaller freezes Django; Tauri builds Windows MSI or Linux AppImage/DEB. See [Desktop.md](./Desktop.md).

## Is this production middleware?

No. It is a **developer testing tool**, not a message broker or device fleet manager.

## How do I report a bug or request a feature?

Use GitHub Issues with the provided templates. See [CONTRIBUTING.md](../CONTRIBUTING.md).

## What license is used?

MIT — see [LICENSE](../LICENSE).
