"""Deterministic metrics and ledger reconciliation, computed only from state."""
import json

import state
from engine import weekly_balance


def report(sim):
    pol = state.policy(sim)
    fo, fn = pol["fare_old"], pol["fare_new"]
    cits = state.rows("SELECT * FROM citizens WHERE sim=?", (sim,))
    biz = state.business(sim)
    ledger = state.rows("SELECT * FROM ledger WHERE sim=?", (sim,))
    attempts = state.rows("SELECT actor, period, activity, outcome, pid FROM attempts WHERE sim=?", (sim,))

    tot = lambda f: round(sum(f(c) * c["cohort"] for c in cits), 2)  # noqa: E731
    base = {c["id"]: json.loads(c["baseline"]) for c in cits}
    b_inc = lambda c: base[c["id"]].get("weekly_income") or base[c["id"]]["hourly_wage"] * base[c["id"]]["weekly_hours"]  # noqa: E731

    # Reconciliation: baseline + sum of ledger deltas must equal stored state.
    deltas = {c["id"]: {"trips": 0, "cafe_spend": 0, "savings_contrib": 0, "income": 0} for c in cits}
    cafe_delta = 0.0
    for t in ledger:
        e = json.loads(t["effects"]) if t["effects"] else {}
        if t["status"] != "applied":
            continue
        if t["kind"] == "citizen_action":
            for k, v in e["delta"].items():
                deltas[e["citizen"]][k] += v
            cafe_delta += e.get("cafe_revenue_delta", 0)
        for key in ("employee_income_delta", "income_delta"):
            for cid, d in e.get(key, {}).items():
                deltas[cid]["income"] += d
    mismatches = []
    for c in cits:
        b, d = base[c["id"]], deltas[c["id"]]
        exp = {"trips": b["weekly_muni_trips"] + d["trips"], "cafe_spend": b["weekly_cafe_spend"] + d["cafe_spend"],
               "savings_contrib": b["weekly_savings"] + d["savings_contrib"], "weekly_income": b_inc(c) + d["income"]}
        for k, v in exp.items():
            if abs(c[k] - v) > 0.01:
                mismatches.append({"citizen": c["id"], "field": k, "expected": v, "actual": c[k]})
    b_rev = json.loads(biz["baseline"])["weekly_revenue"]
    if abs(biz["revenue"] - (b_rev + cafe_delta)) > 0.01:
        mismatches.append({"business": "fogline", "expected": b_rev + cafe_delta, "actual": biz["revenue"]})

    applied = [t for t in ledger if t["status"] == "applied"]
    by_actor = {}
    for a in attempts:
        if a["outcome"] == "started":
            k = f"P{a['period']} {a['actor']}"; by_actor[k] = by_actor.get(k, 0) + 1
    return {
        "policy": pol["summary"],
        "household_transit_spend_weekly": {"before": tot(lambda c: base[c["id"]]["weekly_muni_trips"] * fo),
                                           "after": tot(lambda c: c["trips"] * fn)},
        "discretionary_cafe_spend_weekly": {"before": tot(lambda c: base[c["id"]]["weekly_cafe_spend"]),
                                            "after": tot(lambda c: c["cafe_spend"])},
        "household_savings_weekly": {"before": tot(lambda c: base[c["id"]]["weekly_savings"]),
                                     "after": tot(lambda c: c["savings_contrib"])},
        "modeled_transit_revenue_weekly": {"before": tot(lambda c: base[c["id"]]["weekly_muni_trips"] * fo),
                                           "after": tot(lambda c: c["trips"] * fn)},
        "business_revenue_weekly": {"before": b_rev, "after": biz["revenue"]},
        "business_revenue_change": round(biz["revenue"] - b_rev, 2),
        "citizens_changed_transport": sum(1 for c in cits if c["trips"] != base[c["id"]]["weekly_muni_trips"]),
        "citizens_needing_assistance": [c["id"] for c in cits if c["needs_assistance"]],
        "weekly_balance": {c["id"]: weekly_balance(c, fn) for c in cits},
        "decisions_recorded": len(ledger),
        "transactions_applied": len(applied),
        "transactions_rejected": len(ledger) - len(applied),
        "activity_attempts": by_actor,
        "duplicate_effects": len(mismatches),
        "reconciliation": {"ok": not mismatches, "mismatches": mismatches},
        "periods_completed": len({t["period"] for t in ledger}),
        "assumptions": "Each modeled person stands for a cohort of similar people (cohort_size). "
                       "Exploratory model only; not a forecast of real San Francisco residents.",
    }
