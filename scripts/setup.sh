#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f ".env" && -f ".env.example" ]]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

mkdir -p data/snapshots data/cache

if command -v uv >/dev/null 2>&1; then
  [[ -d backend/.venv ]] || uv venv backend/.venv --python 3.12
  uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
else
  [[ -d backend/.venv ]] || python3 -m venv backend/.venv
  backend/.venv/bin/python -m pip install -r backend/requirements.txt
fi

(
  cd frontend
  npm install
  npm run build
)

echo "Setup complete. Start the server with: ./scripts/run.sh"
