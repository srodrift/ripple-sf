# RIPPLE engineering contract (owned by the coordinator)

## Processes
- **Worker** (`main.py`, port 5002, runs under `diagrid dev run`): the durable simulation. Endpoints under `/ripple/*`.
- **UI server** (`ui_server.py`, port 3000, plain uvicorn, NO Dapr): serves `static/` and `/api/*`. It stays up while the worker is killed. It reads SQLite directly, and proxies or caches whatever needs the worker (workflow status, Relate graph).

## UI API (served by ui_server.py; the frontend uses ONLY these)
- `GET /api/world/{sim}`: same shape as `dev/fixture_world.json`, plus:
  - `worker_online: bool`, `workflow_status: str | null`, `graph_cached: bool`
  - `citizens[].neighborhood` and `citizens[].activity`, where activity is one of `home | commuting | at_work | cafe | evaluating | responding | waiting`
  - `policies`: list of policy records (see the policies schema below)
  - `pulse`: the Society Pulse object (see below)
- `GET /api/worker` → `{online: bool}`
- `GET /api/policies` → the policy library
- `POST /api/start {id, crash_citizen?}` → proxied to the worker
- `POST /api/crash` → proxied to the worker's `/crash/kill`; local dev only
- `POST /api/policy/propose {text}` → `{proposal}`, a policymaker structured proposal, **not applied**
- `POST /api/policy/approve {sim, proposal}` → records the approval. It only takes effect when a new simulation branch starts
- `GET /api/devstatus` → contents of `DEVSTATUS.json`

## Policy record schema (policies.py)
```json
{"id": "muni-fare-2027", "title": "...", "kind": "approved|hypothetical|informational",
 "status_text": "...", "effective": "2027-01-04", "sources": ["https://..."],
 "parameters": {"fare_old": 2.85, "fare_new": 3.00},
 "alternatives": [{"id": "...", "title": "...", "parameters": {...}}],
 "simplifications": "..."}
```

## Society Pulse schema (pulse.py, deterministic, from state only)
```json
{"period": 3, "indicators": {"disposable_income_weekly": {"before":0,"after":0}, ...},
 "hardship": {"count": 0, "citizens": []},
 "wellbeing_index": {"value": 0.0, "formula": "...", "limitations": "..."},
 "alerts": [{"text": "...", "evidence_txn_ids": ["..."]}]}
```

## Ownership
- Coordinator: `workflow.py`, `main.py`, `ui_server.py`, `state.py`, `engine.py`, `graph.py`, `agents.py`, `metrics.py`, `citizens/`, `business/`, `pyproject.toml`, `CONTRACT.md`, `DEVSTATUS.json`, `scripts/`
- Frontend agent: `static/` only
- Policy agent: `policies.py`, `pulse.py`, `policymaker.py`, `tests/test_policy_pulse.py`
- QA agent: `README.md`, `tests/test_core.py`, `CREDITS.md`, and read-only review of everything else

Do not edit files you don't own. Ask the coordinator for an interface change instead.
