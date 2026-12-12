#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if curl -fsS http://127.0.0.1:5003/health >/dev/null 2>&1; then
  echo "Port 5003 already in use by a healthy server; leave it running."
  exit 0
fi
set -a
if [[ -f .env ]]; then source .env; elif [[ -f "$HOME/Workspace/ripple/.env" ]]; then source "$HOME/Workspace/ripple/.env"; fi
set +a
unset RIPPLE_TEST_MODE
: "${OPENAI_API_KEY:?Configure your existing model key locally}"
export RIPPLE_PRICING_DB="$PWD/pricing-v2.db"
export RELATE_PATH="$PWD/ripple-pricing-graph"
uv run diagrid dev run -f pricing.yaml --project "${RIPPLE_PRICING_PROJECT:-go-live}" --approve
