#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export RIPPLE_DB="$PWD/ripple-2-local.db"
export RIPPLE_PRICING_DB="$PWD/pricing-v2.db"
export RIPPLE_WORKER_URL="${RIPPLE_WORKER_URL:-http://127.0.0.1:59999}"
export RIPPLE_PRICING_WORKER_URL="http://127.0.0.1:5003"
export RIPPLE_UI_DEV=0
exec uv run uvicorn ui_server:app --host 127.0.0.1 --port 3003
