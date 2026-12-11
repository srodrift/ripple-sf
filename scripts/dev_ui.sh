#!/usr/bin/env bash
# Start the RIPPLE website on http://localhost:3000 (separate from the worker; survives worker crashes).
cd "$(dirname "$0")/.." && uv sync -q && exec uv run uvicorn ui_server:app --port 3000 --reload --reload-include '*.html' --reload-include '*.js' --reload-include '*.css'
