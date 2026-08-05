# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-08-05

### Added

- Django-based IoT Device Simulator / IoT testing tool for WebSocket payloads
- Dashboard overview for endpoints, schemas, profiles, and fields
- WebSocket endpoint management (`ws://` / `wss://`)
- Schema management with typed fields: number, integer, string, boolean, datetime
- Nested JSON paths via dot-notation field paths
- Payload Builder with live JSON preview
- Field generators: fixed, random, and increment modes
- Auto Send with configurable interval
- Profiles that bundle endpoint, schema, and generator settings
- Schema import / export (JSON)
- Browser-native WebSocket client (connect, disconnect, send, status, message log)
- Local-first SQLite persistence
- Tauri v2 desktop shell for Windows (MSI) and Linux (AppImage, DEB)
- Desktop packaging via PyInstaller + Tauri
- Professional documentation, examples, and GitHub community templates

### Notes

- First public open-source release
- MIT licensed

[1.0.0]: https://github.com/lmjvdl/IoT-simulator/releases/tag/v1.0.0
