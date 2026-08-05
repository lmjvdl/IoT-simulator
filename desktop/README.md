# Desktop shell (Tauri)

Native wrapper only. Application UI and logic live in `../backend/`.

See [docs/Desktop.md](../docs/Desktop.md) for development, environment variables, and packaging.

## Dev

```bash
cd desktop
npm install
npm run dev
```

Or from the repo root: `./scripts/dev.sh desktop`

## Build

1. `../scripts/build-backend.sh` — freeze Django with PyInstaller into `src-tauri/resources/`
2. `npm run build:windows` or `npm run build:linux`
