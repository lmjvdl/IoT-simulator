# Desktop shell (Tauri)

This folder is the native wrapper only. The application UI and business logic live in `../backend/`.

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

See `../docs/desktop-build.md`.
