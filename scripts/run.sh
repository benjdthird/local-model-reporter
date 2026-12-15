#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
export PYTHONPATH="$ROOT_DIR/backend"

exec backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --host "$HOST" --port "$PORT"
