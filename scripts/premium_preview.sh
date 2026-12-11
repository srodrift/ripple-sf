#!/usr/bin/env bash
# Run this checkout's UI with the original Mac project's ledger and dependencies.
set -e
original="${RIPPLE_ORIGINAL:-$HOME/Workspace/ripple}"
preview="$(cd "$(dirname "$0")/.." && pwd)"
cd "$original"
set -a
if [ -f .env ]; then source .env; elif [ -f ../go-live/.env ]; then source ../go-live/.env; fi
set +a
export RIPPLE_WORKER_URL=http://127.0.0.1:5002
export RIPPLE_DB="${RIPPLE_DB:-$original/ripple.db}"
exec uv run --project "$original" python -m uvicorn ui_server:app --app-dir "$preview" --host 127.0.0.1 --port "${RIPPLE_PREVIEW_PORT:-3002}"
