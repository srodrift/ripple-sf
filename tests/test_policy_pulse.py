"""Tests for policies.py, pulse.py and policymaker.py (owned by the policy agent)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import policies  # noqa: E402

POLICY = {"version": "sfmta-2027-01", "summary": "Adult Clipper fare $2.85 -> $3.00 (test)",
          "fare_old": 2.85, "fare_new": 3.00}

HARNESS = f"""
import workflow, json
pol = {POLICY!r}
sim = 'pulse-test'
seeded = workflow.seed_activity(None, {{'sim': sim, 'policy': pol}})
for cid in seeded['citizens']:
    workflow.citizen_decide_activity(None, {{'sim': sim, 'period': 1, 'citizen': cid}})
biz = workflow.business_respond_activity(None, {{'sim': sim}})
for cid in biz['affected_citizens']:
    workflow.citizen_decide_activity(None, {{'sim': sim, 'period': 3, 'citizen': cid}})
rep = workflow.analyst_activity(None, {{'sim': sim}})
print(json.dumps({{'ok': rep['reconciliation']['ok']}}))
"""


# ── Pure functions ──────────────────────────────────────────────────────────
def test_library_schema():
    ids = {p["id"] for p in policies.library()}
    assert ids == {"muni-fare-2027", "sf-minimum-wage", "transit-affordability", "family-zoning"}
    for p in policies.library():
        for k in ("id", "title", "kind", "status_text", "effective", "sources", "parameters",
                  "alternatives", "simplifications"):
            assert k in p
        assert p["kind"] in ("approved", "hypothetical", "informational")
        assert all(s.startswith("https://") for s in p["sources"])
    m = policies.get("muni-fare-2027")["parameters"]
    assert (m["fare_old"], m["fare_new"], m["cash_fare"], m["monthly_m_pass_new"]) == (2.85, 3.00, 3.00, 90.00)
    assert policies.get("sf-minimum-wage")["parameters"]["min_wage"] == 19.61
    assert policies.get("family-zoning")["kind"] == "informational"
    assert {a["id"] for a in policies.get("sf-minimum-wage")["alternatives"]} == {"min-wage-20", "min-wage-21", "min-wage-23"}


def test_apply_min_wage():
    maya = {"hourly_wage": 20.0, "weekly_hours": 34}
    assert policies.apply_min_wage(maya, 21) == {"weekly_income_delta": 34.0, "hourly_wage_new": 21.0}
    assert policies.apply_min_wage({"hourly_wage": 24, "weekly_hours": 37}, 21)["weekly_income_delta"] == 0
    assert policies.apply_min_wage({"hourly_wage": 0, "weekly_hours": 0, "weekly_income": 1900}, 23) == \
        {"weekly_income_delta": 0.0, "hourly_wage_new": 0.0}


def test_business_labor_delta():
    emps = [{"hourly_wage": 22, "weekly_hours": 34}, {"hourly_wage": 24, "weekly_hours": 37}]
    assert policies.business_labor_delta(emps, 23) == 34.0
    assert policies.business_labor_delta(emps, 21) == 0.0
    assert policies.business_labor_delta(emps, 25) == 34 * 3 + 37


def test_transit_subsidy():
    assert policies.transit_subsidy({"weekly_income": 430, "trips": 14}, 5, 1000) == 5.0
    assert policies.transit_subsidy({"weekly_income": 1900, "trips": 10}, 5, 1000) == 0.0
    assert policies.transit_subsidy({"weekly_income": 430, "trips": 0}, 5, 1000) == 0.0


def test_daily_cap_cost():
    assert policies.daily_cap_cost(10, 3.0, 6.0) == 30.0          # 2/day, never above cap
    assert policies.daily_cap_cost(14, 3.0, 6.0) == 30.0          # 3,3,3,3,2 trips -> capped at 6 each day
    assert policies.daily_cap_cost(14, 3.0, None) == 42.0
    assert policies.daily_cap_cost(0, 3.0, 6.0) == 0.0


# ── Pulse against a real harness database ───────────────────────────────────
@pytest.fixture(scope="module")
def sim_db(tmp_path_factory):
    d = tmp_path_factory.mktemp("ripple")
    env = {**os.environ, "RIPPLE_TEST_MODE": "1", "RIPPLE_DB": str(d / "ripple.db"),
           "RELATE_PATH": str(d / "graph")}
    env.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)
    r = subprocess.run([sys.executable, "-c", HARNESS], cwd=ROOT, env=env, capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    assert '"ok": true' in r.stdout
    return str(d / "ripple.db")


def test_pulse(sim_db, monkeypatch):
    import state
    monkeypatch.setattr(state, "DB", sim_db)
    import pulse
    p = pulse.pulse("pulse-test")
    assert p["period"] == 3
    ind = p["indicators"]
    for k in ("disposable_income_weekly", "transport_cost_pct_income_avg", "household_savings_weekly",
              "business_revenue_weekly", "business_labor_expense_weekly", "modeled_employment_hours_weekly",
              "financial_hardship_count", "transit_fare_revenue_weekly", "simulated_economic_activity_weekly"):
        assert set(ind[k]) == {"before", "after"}
    # Test-mode rule: café customers cut café spend, so café revenue falls; fare rises 2.85 -> 3.00.
    assert ind["business_revenue_weekly"]["before"] == 9000
    assert ind["business_revenue_weekly"]["after"] < 9000
    assert ind["transit_fare_revenue_weekly"]["after"] > ind["transit_fare_revenue_weekly"]["before"]
    # Before: customers are cohorts of 40, café staff (Maya, Tomás) count once:
    # (daniel 10 + leo 14 + ruth 8 + priya 6) x 40 + maya 10 + tomas 12 = 1542 trips x $2.85
    assert ind["transit_fare_revenue_weekly"]["before"] == round(1542 * 2.85, 2)
    # Café cut a Fogline employee's hours by 4 in test mode -> employment hours fall by 4.
    assert ind["modeled_employment_hours_weekly"]["before"] == 71
    assert ind["modeled_employment_hours_weekly"]["after"] == 67
    assert 0.0 <= p["wellbeing_index"]["value"] <= 1.0
    assert p["wellbeing_index"]["formula"] and p["wellbeing_index"]["limitations"]
    assert p["hardship"]["count"] == len(p["hardship"]["citizens"])
    assert p["reconciliation_ok"] is True
    import state as s
    txns = {r["txn_id"] for r in s.rows("SELECT txn_id FROM ledger WHERE sim='pulse-test'")}
    fell = [a for a in p["alerts"] if a["type"] == "income_fell"]
    assert fell, p["alerts"]
    for a in p["alerts"]:
        assert set(a["evidence_txn_ids"]) <= txns
    assert fell[0]["evidence_txn_ids"] == ["pulse-test:p2:fogline:operations-response"]
    # Deterministic
    assert pulse.pulse("pulse-test") == p


# ── Policymaker (test mode) ─────────────────────────────────────────────────
def test_propose_min_wage(monkeypatch):
    monkeypatch.setenv("RIPPLE_TEST_MODE", "1")
    import policymaker
    p = policymaker.propose("what if minimum wage goes to $21")
    assert p["policy_id"] == "sf-minimum-wage"
    assert p["alternative_id"] == "min-wage-21"
    assert p["parameters"]["min_wage"] == 21
    assert p["supported"] is True and p["mode"] == "test-mode" and p["applied"] is False
    assert set(p["metrics"]) <= set(policymaker.PULSE_METRICS)


def test_propose_unsupported(monkeypatch):
    monkeypatch.setenv("RIPPLE_TEST_MODE", "1")
    import policymaker
    assert policymaker.propose("ban cars on Market Street forever")["supported"] is False
    assert policymaker.propose("what does family zoning do to rent")["supported"] is False
    assert policymaker._validate({"policy_id": "made-up"})["supported"] is False
    cat = policymaker.answer_catalog()
    assert {c["policy_id"] for c in cat} == {p["id"] for p in policies.POLICIES}
