#!/usr/bin/env bash
# Build Tauri desktop packages (requires a prior backend build for release).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/desktop"

if [[ ! -d node_modules ]]; then
  npm install
fi

BUNDLE="${1:-}"
case "$BUNDLE" in
  windows|msi)
    npm run build:windows
    ;;
  linux)
    npm run build:linux
    ;;
  "")
    npm run build
    ;;
  *)
    echo "Usage: $0 [windows|linux]"
    exit 1
    ;;
esac

echo "Artifacts are under desktop/src-tauri/target/release/bundle/"
