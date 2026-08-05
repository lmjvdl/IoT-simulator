#!/usr/bin/env bash
# Build the frozen Django backend binary with PyInstaller.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND="$ROOT/backend"
VENV_PYTHON="${IOT_SIMULATOR_PYTHON:-$ROOT/.venv/bin/python}"
OUT_DIR="$ROOT/desktop/src-tauri/resources"

if [[ ! -x "$VENV_PYTHON" ]]; then
  VENV_PYTHON="$(command -v python3 || command -v python)"
fi

cd "$BACKEND"
"$VENV_PYTHON" -m pip install -q -r requirements.txt
"$VENV_PYTHON" -m PyInstaller --noconfirm --clean iot_simulator_backend.spec

mkdir -p "$OUT_DIR"
BIN_SRC="$BACKEND/dist/iot-simulator-backend"
if [[ -f "${BIN_SRC}.exe" ]]; then
  cp "${BIN_SRC}.exe" "$OUT_DIR/iot-simulator-backend.exe"
  echo "Wrote $OUT_DIR/iot-simulator-backend.exe"
else
  cp "$BIN_SRC" "$OUT_DIR/iot-simulator-backend"
  chmod +x "$OUT_DIR/iot-simulator-backend"
  echo "Wrote $OUT_DIR/iot-simulator-backend"
fi
