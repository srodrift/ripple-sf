"""Core tests for RIPPLE (owned by QA): crash-after-commit idempotency, engine
validation, a full stacked-policy run, Relate Cypher queries, and the UI server
while no worker runs. All runs use RIPPLE_TEST_MODE=1 (labelled rule, no LLM)."""
import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_TMP = Path(tempfile.mkdtemp(prefix="ripple-core-"))

# Environment MUST be set before importing project modules: state.DB and graph._PATH read it at import.
os.environ["RIPPLE_TEST_MODE"] = "1"
os.environ["RIPPLE_DB"] = str(_TMP / "ripple.db")
os.environ["RELATE_PATH"] = str(_TMP / "graph")
os.environ["RIPPLE_WORKER_URL"] = "http://127.0.0.1:59"   # nothing listens here: worker offline
os.environ.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
import graph  # noqa: E402
import state  # noqa: E402
import workflow  # noqa: E402


def _main_constants():
    """POLICY and SCENARIOS from main.py without importing it (main starts a Dapr runtime)."""
    tree = ast.parse((ROOT / "main.py").read_text())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("POLICY", "SCENARIOS"):
            out[node.targets[0].id] = ast.literal_eval(node.value)
    return out["POLICY"], out["SCENARIOS"]


POLICY, SCENARIOS = _main_constants()

CRASH_HARNESS = """
import sys, workflow
sim, pol = sys.argv[1], __import__('json').loads(sys.argv[2])
seeded = workflow.seed_activity(None, {'sim': sim, 'policy': pol})
workflow.arm_crash(1, 'priya')
for cid in seeded['citizens']:
    workflow.citizen_decide_activity(None, {'sim': sim, 'period': 1, 'citizen': cid})
print('NO CRASH')
"""


def run_sim(sim, scenario):
    """Same activity order as workflow.ripple_workflow, called directly with ctx=None."""
    seeded = workflow.seed_activity(None, {"sim": sim, "policy": POLICY})
    p1 = [workflow.citizen_decide_activity(None, {"sim": sim, "period": 1, "citizen": c})
          for c in seeded["citizens"]]
    pols = [workflow.policy_activity(None, {"sim": sim, **p}) for p in scenario if p["period"] == 2]
    biz = workflow.business_respond_activity(None, {"sim": sim})
    affected = set(biz["affected_citizens"]) | {a for r in pols for a in r["affected"]}
    for p in [x for x in scenario if x["period"] == 3]:
        r = workflow.policy_activity(None, {"sim": sim, **p})
        pols.append(r)
        affected |= set(r["affected"])
    p3 = [workflow.citizen_decide_activity(None, {"sim": sim, "period": 3, "citizen": c})
          for c in sorted(affected)]
    rep = workflow.analyst_activity(None, {"sim": sim})
    return {"p1": p1, "policies": pols, "biz": biz, "p3": p3, "report": rep}


# (a) crash after commit ──────────────────────────────────────────────────────
def test_crash_after_commit_is_idempotent():
    sim = "core-crash"
    env = {**os.environ}
    r = subprocess.run([sys.executable, "-c", CRASH_HARNESS, sim, json.dumps(POLICY)], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 1, (r.returncode, r.stdout[-2000:], r.stderr[-3000:])
    assert "NO CRASH" not in r.stdout
    txn = f"{sim}:p1:priya:transport-response"
    assert state.existing_txn(txn) is not None, "priya's txn must be committed before the crash"
    assert state.existing_txn(f"{sim}:p1:ruth:transport-response") is None, "crash stops the run at priya"

    before = state.business(sim)["revenue"]
    out = workflow.citizen_decide_activity(None, {"sim": sim, "period": 1, "citizen": "priya"})
    assert out["duplicate_prevented"] is True
    assert out["txn_id"] == txn
    assert state.business(sim)["revenue"] == before, "rerun must not re-apply café revenue"
    n = state.one("SELECT count(*) n FROM ledger WHERE sim=? AND actor='priya' AND period=1", (sim,))["n"]
    assert n == 1
    outcomes = [a["outcome"] for a in state.rows(
        "SELECT outcome FROM attempts WHERE sim=? AND actor='priya' AND period=1 ORDER BY id", (sim,))]
    assert outcomes.count("started") == 2
    assert outcomes.count("reconciled") == 1


# (b) engine rejects infeasible actions ───────────────────────────────────────
def _cit(**kw):
    base = {"weekly_income": 1050, "fixed": 820, "trips": 12, "discretionary_trips": 4,
            "cafe_spend": 45, "savings_contrib": 80, "options": ["muni"]}
    return {**base, **kw}


def A(**kw):
    kw.setdefault("reasoning", "test")
    return engine.CitizenAction(**kw)


def test_validate_rejects_cafe_below_zero():
    ok, reason, new = engine.validate_citizen(
        _cit(), A(action="adjust_discretionary_spending", cafe_spend_change=-60), 3.0)
    assert not ok and new is None and "below $0" in reason


def test_validate_rejects_walk_without_option():
    ok, reason, _ = engine.validate_citizen(_cit(options=["muni"]),
                                            A(action="walk_or_cycle", muni_trips_change=-2), 3.0)
    assert not ok and "walking or cycling" in reason
    ok, _, new = engine.validate_citizen(_cit(options=["muni", "walk"]),
                                         A(action="walk_or_cycle", muni_trips_change=-2), 3.0)
    assert ok and new["trips"] == 10


def test_validate_rejects_negative_budget():
    poor = _cit(weekly_income=300, fixed=280, trips=10, cafe_spend=0, savings_contrib=0)
    ok, reason, _ = engine.validate_citizen(poor, A(action="maintain"), 3.0)
    assert not ok and "short" in reason
    ok, _, new = engine.validate_citizen(poor, A(action="request_assistance"), 3.0)
    assert ok and new["needs_assistance"] == 1


def test_validate_rejects_increases_and_overcuts():
    assert not engine.validate_citizen(_cit(), A(action="maintain", muni_trips_change=1), 3.0)[0]
    assert not engine.validate_citizen(_cit(), A(action="reduce_discretionary_trips",
                                                 muni_trips_change=-5), 3.0)[0]
    assert not engine.validate_citizen(_cit(), A(action="modify_savings", savings_change=-81), 3.0)[0]


# (c) full stacked-policy run ─────────────────────────────────────────────────
def test_full_run_fare_wage21_subsidy():
    sim = "core-full"
    out = run_sim(sim, SCENARIOS["fare+wage21+subsidy"])
    rep = out["report"]
    assert rep["reconciliation"]["ok"] is True, rep["reconciliation"]
    assert rep["duplicate_effects"] == 0
    assert rep["periods_completed"] == 3
    assert {p["txn_id"] for p in out["policies"]} == {f"{sim}:p2:policy:sf-minimum-wage",
                                                      f"{sim}:p3:policy:transit-subsidy"}
    assert out["policies"][0]["affected"] == ["maya"]          # only Maya earns < $21 (via Relate WORKS_FOR)
    assert all(r["agent"]["mode"] == "test-mode" for r in out["p1"])
    # Rerunning every activity changes nothing (ledger refuses duplicates).
    n = state.one("SELECT count(*) n FROM ledger WHERE sim=?", (sim,))["n"]
    again = run_sim(sim, SCENARIOS["fare+wage21+subsidy"])
    assert all(r["duplicate_prevented"] for r in again["p1"] + again["p3"] + again["policies"])
    assert state.one("SELECT count(*) n FROM ledger WHERE sim=?", (sim,))["n"] == n
    assert again["report"]["reconciliation"]["ok"] is True
    print("LOCAL TEST-MODE RESULT", json.dumps({k: rep[k] for k in (
        "business_revenue_weekly", "citizens_changed_transport", "citizens_needing_assistance",
        "decisions_recorded", "transactions_applied", "transactions_rejected", "duplicate_effects")}))


# (d) Relate Cypher queries ───────────────────────────────────────────────────
def test_graph_employees_and_customers():
    sim = "core-graph"
    workflow.seed_activity(None, {"sim": sim, "policy": POLICY})
    assert sorted(graph.employees_of(sim, "fogline")) == ["maya", "tomas"]
    assert sorted(graph.customers_of(sim, "fogline")) == ["daniel", "leo", "priya", "ruth"]
    assert graph.employees_of("no-such-sim", "fogline") == []


# (e) UI server with no worker ────────────────────────────────────────────────
def test_ui_server_without_worker():
    from fastapi.testclient import TestClient
    import ui_server
    sim = "core-ui"
    workflow.seed_activity(None, {"sim": sim, "policy": POLICY})
    client = TestClient(ui_server.app)
    w = client.get(f"/api/world/{sim}").json()
    assert w["exists"] is True
    assert w["worker_online"] is False
    assert w["graph_cached"] is False
    assert client.get("/api/world/never-started").json()["exists"] is False
    r = client.post("/api/crash")
    assert r.status_code == 200 and r.json()["worker_online"] is False
    assert client.get("/api/worker").json()["online"] is False
