# RIPPLE

A durable simulation of how one San Francisco policy change spreads through a
small, connected society, built at the Durable Agents Hack Day (Dec 11, 2026).

## Review the submission

The consolidated branch is `submission/ripple-sf`. Run the following from its root with Python 3.12 and uv to explore both saved experiments without a worker or API key.

```bash
uv run --no-project --with fastapi --with uvicorn --with requests --with pyyaml python -m uvicorn ui_server:app --host 127.0.0.1 --port 3000
```

1. Open the [Bay Light city](http://127.0.0.1:3000/?recorded&sim=ripple-stress-1400). Select Fogline Café, Priya or the Durable Memory Vault.
2. Compare [both policy experiments](http://127.0.0.1:3000/records#futures) and inspect [Priya's recovery](http://127.0.0.1:3000/records?sim=ripple-demo-1330#replay).
3. Open the [Nasiko Policy Advisor](https://app.nasiko.com/chat?agent=f7254fe7-f796-4260-9d6e-b73b0945a5ee) with workspace access. Ask it to compare Maya's finances and Fogline's margin, cite transactions and propose one intervention. Sending a question can incur model usage. Opening the city alone sends nothing to Nasiko.

The [deployed agent](https://app.nasiko.com/agents/f7254fe7-f796-4260-9d6e-b73b0945a5ee) is available to workspace members. The [advisor deployment report](NASIKO.md) covers the model call and its scope. The [Diagrid evidence](evidence/) documents the two worker recoveries.

## Problem and solution

**Problem.** A small policy change (a 15-cent Muni fare increase) does not stay
small. A commuter trims her café habit, the café loses revenue, the owner cuts a
barista's hours, and now the barista has a budget problem. Multi-agent
simulations of this kind are long-running and make paid model calls with real
economic side effects. If the process crashes halfway, a naive rerun applies the
same decision twice: double revenue losses, double hour cuts, wrong conclusions.

**Solution.** RIPPLE runs the society as a **durable Diagrid (Dapr) workflow**.
Each citizen and the café are **CrewAI agents** that propose an action, a
**deterministic engine** checks it, and every accepted effect lands in an
**idempotent SQLite ledger** under a stable transaction ID. Who a consequence
reaches (employees, regular customers) is decided by **Cypher queries on a Relate
graph**, not by hardcoded lists. If the worker is killed after a transaction
commits but before Diagrid records the activity, the restarted workflow
**reconciles** with the ledger instead of re-applying the effect or calling the
model again.

## Architecture

```
                         browser
                            |
                  http://localhost:3000
                            |
   +------------------------v-------------------------+
   | ui_server.py  (uvicorn, NO Dapr, port 3000)      |   stays up while the
   | static/ + /api/*  reads SQLite directly          |   worker is killed;
   | proxies/caches worker-only data (status, graph)  |   graph shown as cached
   +-----------+----------------------------+---------+
               | HTTP proxy                 | SQLite (read)
               v                            |
   +-----------------------------------+    |
   | main.py worker (port 5002)        |    |
   | run by: diagrid dev run           |<---+--------------------------+
   |  -f ripple.yaml --project go-live  |    |                          |
   +----------------+------------------+    |                          |
                    | Dapr Workflow         |                          |
                    v                       v                          |
   +-------------------------------+  +----------------------------+   |
   | Diagrid Catalyst (managed     |  | state.py  SQLite ledger    |   |
   | workflow engine + history)    |  | commit_txn(): check+write  |   |
   +-------------------------------+  | +mutation in ONE txn       |   |
                                      +----------------------------+   |
   workflow.py activities:                                             |
     seed -> citizen_decide x6 (P1) -> [policy_activity P2]            |
       -> business_respond (P2) -> [policy_activity P3]                |
       -> citizen_decide for affected (P3) -> analyst (metrics.py)     |
                                                                       |
   agents.py  CrewAI agents (propose)  -> engine.py (validate) --------+
   graph.py   Relate embedded graph, Cypher: WORKS_FOR, SPENDS_AT, KNOWS
   tracing.py OpenTelemetry spans (OTLP/HTTP) -> optional collector (unverified for original runs)
   policies.py / pulse.py / policymaker.py  policy library, Society Pulse,
              natural-language "what if" proposals (never auto-applied)
```

## Sponsor integrations

| Sponsor | What RIPPLE uses | Status |
|---|---|---|
| **Diagrid** | Dapr Workflow on Diagrid Catalyst: durable activities, retry policy, same-instance recovery after a worker kill | **Verified on Diagrid.** RIPPLE runs `ripple-demo-1330` and `ripple-stress-1400` were killed mid-run and recovered to COMPLETED on the same instance (see Results). The official Diagrid Python quickstart crash test also passed (`golive-proof-1215`). RIPPLE runs as app `ripple` inside the existing `go-live` project because the org has a 3-project cap. |
| **CrewAI** | One agent per citizen and one for the café, structured output (`CitizenAction`, `BusinessAction`) | **Verified with real model calls** in both Diagrid runs (every decision `mode: crewai`, OpenAI token usage logged). Without a key, `RIPPLE_TEST_MODE=1` swaps in a rule labelled `test-mode`; it is never presented as AI. |
| **Relate (Neo4j-compatible, embedded)** | Society graph; Cypher decides who a consequence reaches; decision -> impact -> affected chains | Verified locally (tests/test_core.py `test_graph_employees_and_customers`). |
| **Nasiko** | [Containerized Policy Advisor](NASIKO.md) using A2A and the Nasiko model router | Hosted `ripple-impact` 1.0.0 ran with `gemini-4-hydrogen`. Operator reported **5.7K tokens and $0.0337** for the comparison. This excludes the Diagrid worker. |

## Setup

Requirements: Python 3.12/3.13, [uv](https://docs.astral.sh/uv/), the Diagrid
CLI (logged in, with a project named `ripple`; see the Diagrid
catalyst-quickstarts `workflow/python` README for install and login).

```bash
cd ripple
cp .env.example .env        # fill OPENAI_API_KEY; optional worker OTEL_* settings
uv sync
```

`.env` is git-ignored. Never commit real values.

## Run

**Website** (separate from the worker, survives worker crashes):

```bash
./scripts/dev_ui.sh          # -> http://localhost:3000
```

**Worker + recovery proof on Diagrid:**

```bash
./scripts/proof_ripple.sh <instance-id> [crash-citizen]   # default crash citizen: priya
# e.g. ./scripts/proof_ripple.sh ripple-demo-1 priya
```

Evidence (start response, final status, world snapshot, worker logs) is written
to `evidence/<instance-id>/`.

### Interruption and recovery, by hand

```bash
# 1. Start the worker (terminal A)
uv run diagrid dev run -f ripple.yaml --project go-live --approve

# 2. Start a simulation with a crash armed after Priya's period-1 commit (terminal B)
curl -s -X POST http://localhost:5002/ripple/start -H 'Content-Type: application/json' \
  -d '{"id":"ripple-demo-1","crash_citizen":"priya"}'
#   (or kill the worker at any time: curl -X POST http://localhost:5002/crash/kill,
#    or the "crash" button on the website, which calls POST /api/crash)

# 3. The worker exits with code 1 right after Priya's ledger transaction commits.
#    Restart it with the SAME command, run file, project and app ID:
uv run diagrid dev run -f ripple.yaml --project go-live --approve

# 4. Watch the same instance finish
curl -s http://localhost:5002/ripple/status/ripple-demo-1
curl -s http://localhost:5002/ripple/world/ripple-demo-1 | python3 -m json.tool | less
```

Expected in the worker logs: `P1 CITIZEN priya deciding` twice, and once
`P1 CITIZEN priya RECONCILED: ... already committed, NOT re-applying (no new model call)`.

Fault injection exists only when `RIPPLE_ENABLE_FAULT_INJECTION=1`
(set in `ripple.yaml` for local dev). Never set it in a deployed environment.

**Finding the instance in the Diagrid console.** The workflow instance ID is the
`id` you passed to `/ripple/start` (the proof script prints it as
`Workflow instance ID: ...`). Open:

```
https://catalyst.diagrid.io/workflows/ripple/<instance-id>?project=go-live
```

The same ID appears as `ripple.sim_id` on every trace span and as the `sim`
column in the SQLite ledger.

## Recorded runs (`/records`)

`http://localhost:3000/records` replays **saved evidence only**. Nothing is re-executed. Every page is labelled RECORDED.

- **Alternative Futures:** `ripple-demo-1330` and `ripple-stress-1400` side by side. Same citizens and baseline, different policy stacks.
- **Citizen Diaries:** each citizen's memories, ledger decisions (including rejected ones) and the events that named them, in week order.
- **Recovery Replay:** the recorded attempts table (timestamps, worker process IDs) together with the proof script's summary lines. It shows worker 1's commits, the kill, worker 2 reconciling Priya's committed transaction, and completion on the same Diagrid instance.

## Idempotency mechanism

- **Stable transaction IDs:** `{sim}:p{period}:{actor}:{action}`, for example
  `ripple-demo-1:p1:priya:transport-response`,
  `ripple-demo-1:p2:fogline:operations-response`,
  `ripple-demo-1:p2:policy:sf-minimum-wage`. The ID is the same on every retry.
- **One SQLite transaction** (`state.commit_txn`, `BEGIN IMMEDIATE`): the
  duplicate check, the ledger row and the state mutation (citizen budget, café
  revenue, events, memories) commit together or not at all.
- **Reconcile path:** at the start of each activity, if the transaction ID is
  already in the ledger, the activity returns the committed result with
  `duplicate_prevented: true`, records a `reconciled` attempt and **makes no
  model call**.
- **Verification:** `metrics.report` recomputes every citizen and the café from
  their baselines plus the ledger deltas and compares with stored state;
  `duplicate_effects` counts mismatches (must be 0).
- **Agents propose, the engine decides:** `engine.validate_citizen` /
  `validate_business` reject infeasible proposals (negative café spend, walking
  without a walk/bike option, a negative budget without requesting assistance,
  cutting more hours than worked). Rejections are logged as events and the agent
  gets one retry with the reason.

## Policies (policies.py)

| Policy | Label | Used in the simulation | Sources |
|---|---|---|---|
| Muni fare changes effective Jan 4, 2027: adult Clipper single ride $2.85 -> $3.00 | **Approved** (SFMTA FY2026-27/27-28 budget) | Yes: the base change in every run | [notice](https://www.sfmta.com/notices/muni-fare-changes-effective-jan-4-2027), [fares](https://www.sfmta.com/getting-around/muni/fares), [budget](https://www.sfmta.com/project-updates/sfmta-approved-budget-fy-2026-27-and-fy-2027-28) |
| SF minimum wage $19.61/hr (from July 1, 2026) | **Approved** (baseline) | Baseline wage for Maya | [SF.gov wage history PDF](https://media.api.sf.gov/documents/2026_Historical_San_Francisco_Minimum_Wage_Rates_M9ynRNo.pdf) |
| Minimum wage $21/hr (also $20, $23 alternatives) | **Hypothetical** | Scenario `fare+wage21`, `fare+wage21+subsidy` (period 2) | as above |
| $10/wk transit subsidy for households under $800/wk | **Hypothetical** | Scenario `fare+wage21+subsidy` (period 3) | - |
| Fare alternatives: keep $2.85, $3.25, targeted subsidy, daily cap ($6.00) | **Hypothetical** | Library and policymaker only | SFMTA budget page (daily capping targeted for Summer 2027) |
| Free Muni, Lifeline / Clipper START | **Approved**, existing programs | Context only, not simulated | [Free Muni](https://www.sfmta.com/getting-around/muni/fares/free-muni), [Lifeline](https://www.sfmta.com/fares/lifeline-pass) |
| SF Family Zoning Plan | **Informational** | Not simulated (RIPPLE does not model rent) | [SF Planning](https://sfplanning.org/sf-family-zoning-plan) |

Scenarios (`main.SCENARIOS`): `fare-only`, `fare+wage21`, `fare+wage21+subsidy`
(default). Proposals from the policymaker are **never applied** to a running
simulation; an approval only applies to a new simulation branch.

## Assumptions and limitations

- Six fictional citizens and one fictional café. Each customer citizen stands for
  a **cohort** of 40 similar people (`cohort_size`); café staff (Maya, Tomás)
  have cohort 1.
- **Exploratory, not a forecast.** Numbers show how effects can propagate under
  stated assumptions; they are not predictions about real San Francisco
  residents or businesses.
- Every trip is charged the adult single-ride fare; passes, transfers and
  discount fares are not modeled.
- The **daily fare cap is not wired** into the workflow: `policies.daily_cap_cost`
  exists and is tested, but no scenario uses it.
- Minimum wage: only hourly workers below the new wage are raised; payroll taxes,
  benefits and ripple raises are ignored.
- Three periods (weeks); one business; the café's part-time staff are not modeled.
- Model output never writes state directly; only validated, deterministic
  effects do. Metrics come from `metrics.py`, never from a model.

## Results

Fill these rows only from `evidence/<instance-id>/` produced by
`scripts/proof_ripple.sh`.

| Run | Where | Agent mode | Final status | Priya P1 executions | Reconciled | Ledger txns | Duplicate effects | Reconciles |
|---|---|---|---|---|---|---|---|---|
| `ripple-demo-1330`: actual fare + $21 wage + $10 subsidy, crash after Priya's P1 commit | Diagrid | CrewAI | COMPLETED | 2 | 1 | 11 (10 applied, 1 rejected) | 0 | yes |
| `ripple-stress-1400`: STRESS TEST $5 fare + $25 wage, crash after Priya's P1 commit | Diagrid | CrewAI | COMPLETED | 2 | 1 | 10 (8 applied, 2 rejected) | 0 | yes |
| Quickstart crash test (`golive-proof-1215`, unmodified official Diagrid sample) | Diagrid | n/a | COMPLETED; fast activity ran once, slow activity retried | n/a | n/a | n/a | n/a | n/a |

Emergent chains recorded in those runs (from the Relate graph via `scripts/proof_ripple.sh`):

- **1330:** Daniel cut café spending (−$200/wk cohort) and Priya cut trips and café visits (−$600/wk cohort). The $21 minimum wage then raised Maya's income by $47.26/wk, and Fogline Café cut her hours (−$105/wk). Maya's period-3 proposal would have left her budget $2/wk short, so the rules rejected it. Health Monitor: Maya's weekly balance went from $38.24 to −$5.00, and Fogline's margin from $700 to −$42.26/wk.
- **1400:** All six citizens changed their transport. The $25 wage raised Maya's income by $183.26/wk and Tomás's by $37/wk. The café then cut Maya's hours (−$125/wk). Maya's and Tomás's period-3 proposals asked for more trip cuts than they had available, so both were rejected.

**Note:** `proof_ripple.sh` was accidentally run a second time with the instance ID `ripple-stress-1400`. That second run started nothing: it overwrote that folder's `01-start.json` and appended a block to `summary.txt` that recounts the first run's log lines. See [`evidence/ripple-stress-1400/NOTE-repeated-invocation.md`](evidence/ripple-stress-1400/NOTE-repeated-invocation.md). `evidence/ripple-demo-1340/` is an attempt that never started, because the org's 3-project cap stopped it; it's kept for transparency. The script now refuses to reuse an instance ID.

Evidence lives in `evidence/<instance-id>/`: summary, worker logs from before and after the crash, final status and world snapshot.

**Local test-mode, not Diagrid** (`pytest tests/test_core.py`, activities
called directly, `RIPPLE_TEST_MODE=1`, rule not an LLM):

| Check | Observed |
|---|---|
| Crash after Priya's P1 commit, then rerun | worker process exit code 1; rerun `duplicate_prevented: true`; 1 ledger txn for Priya P1; 2 `started` attempts, 1 `reconciled`; café revenue unchanged by the rerun |
| Scenario `fare+wage21+subsidy` | 11 ledger txns (11 applied, 0 rejected); reconciliation ok; duplicate effects 0; café revenue/wk 9000 -> 7000 (test-mode rule: each customer cuts café spend $10/wk) |
| Rerun every activity of that scenario | all `duplicate_prevented`; ledger count unchanged; still reconciles |

## Simulated services disclosure

All citizens (Maya, Tomás, Priya, Daniel, Ruth, Leo) and Fogline Café are
**fictional**. No real people, businesses or personal data are used. Muni, the
SFMTA and City Hall appear only as the sources of the public policies above.
The café, its revenue and its staffing decisions are simulated.

## Built today

Everything in this repository was written at the Durable Agents Hack Day on
Dec 11, 2026: the RIPPLE workflow and activities, ledger, engine, Relate graph
model, CrewAI prompts, policy library, Society Pulse, policymaker, UI server,
frontend, scripts and tests. The durability pattern (crash arming,
same-instance restart) is adapted from the Diagrid quickstart credited below.

## Credits and reused code

- **Diagrid catalyst-quickstarts, `workflow/python`**, at commit `78696d1`:
  worker startup pattern (`main.py`) and read-and-clear crash arming
  (`workflow.py`). The repository has **no LICENSE file at its root**:
  **TODO: confirm reuse terms with the organizers.**
- **Design references (concepts only, no code or assets copied):**
  - [Project Safe House](https://github.com/atomic-junky/Project-Safe-House) (MIT): room-grid pathing with elevator legs, and camera drag/zoom easing.
  - [fallout-shelter-save-editor](https://github.com/kaotickj/fallout-shelter-save-editor): licensed **AGPL-3.0**. We used only the ideas of its floor-by-column room grid and its per-resident location list. No source code or assets were reused.
  - All RIPPLE art (characters, rooms, skyline) is original inline SVG/CSS.
- Libraries (from `pyproject.toml`):

| Library | License |
|---|---|
| dapr, dapr-ext-workflow | Apache-2.0 |
| relate-db | Apache-2.0 |
| crewai | MIT |
| opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http | Apache-2.0 |
| fastapi | MIT |
| uvicorn | BSD-3-Clause |
| pyyaml | MIT |
| requests | Apache-2.0 |

See [CREDITS.md](CREDITS.md).

## Tests

```bash
uv run pytest -q tests
```
