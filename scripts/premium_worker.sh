#!/usr/bin/env bash
# Always launch from the original checkout. Never start a second listener.
set -e
cd "${RIPPLE_ORIGINAL:-$HOME/Workspace/ripple}"
if curl -fsS --max-time 2 http://127.0.0.1:5002/health >/dev/null 2>&1; then
  echo "Port 5002 is already serving health checks. Leave the existing worker running."
  exit 0
fi
set -a
if [ -f .env ]; then source .env; elif [ -f ../go-live/.env ]; then source ../go-live/.env; fi
set +a
unset RIPPLE_TEST_MODE
: "${OPENAI_API_KEY:?Missing local OpenAI key}"
exec uv run diagrid dev run -f ripple.yaml --project go-live --approve
