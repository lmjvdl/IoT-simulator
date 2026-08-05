#!/usr/bin/env bash
# Development helpers for Django and the Tauri shell.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV_PYTHON="${IOT_SIMULATOR_PYTHON:-$ROOT/.venv/bin/python}"

cmd="${1:-}"
shift || true

case "$cmd" in
  django)
    cd "$ROOT/backend"
    exec "$VENV_PYTHON" manage.py "$@"
    ;;
  runserver)
    cd "$ROOT/backend"
    exec "$VENV_PYTHON" manage.py runserver "$@"
    ;;
  desktop)
    cd "$ROOT/desktop"
    if [[ ! -d node_modules ]]; then
      npm install
    fi
    exec npm run dev
    ;;
  test)
    cd "$ROOT/backend"
    exec "$VENV_PYTHON" manage.py test "$@"
    ;;
  *)
    cat <<EOF
Usage: $0 <command> [args]

Commands:
  django <args>   Run manage.py (from backend/)
  runserver       Start Django development server
  desktop         Start Tauri shell (spawns Django automatically)
  test            Run Django tests
EOF
    exit 1
    ;;
esac
