"""Society Pulse: deterministic indicators, well-being index and evidence-linked
alerts, computed ONLY from persisted state (state.rows / metrics.report).

"before" = each citizen's/business's seeded baseline at the old fare;
"after"  = current stored state at the new fare. All sums are cohort-weighted
(each modeled citizen stands for `cohort` similar people), except business
figures, which are for the single modeled business.
"""
import json

import metrics
import state

FORMULA = ("wellbeing_index = (1/N) * sum over the N modeled citizens (each counts equally) of "
           "0.5*[weekly balance >= 0] + 0.25*[savings contribution >= baseline] + "
           "0.25*[not needing assistance]; 1.0 = everyone solvent, saving as before, "
           "no assistance; 0.0 = nobody.")
LIMITATIONS = ("Built from 6 modeled citizens standing for cohorts and one modeled café; ignores rent, "
               "taxes, benefits, non-modeled businesses and non-financial well-being. Exploratory, not a "
               "forecast of real San Francisco residents.")
ACTIVITY_DEF = ("Simulated economic activity = household spending at modeled businesses (café spend of the "
                "café's customers, cohort-weighted) + household Muni fares. It counts each dollar once, at the "
                "point a household spends it; business labor costs and wages are NOT added because they are "
                "paid out of that same revenue (adding them would double count).")


def _base(c):
    return json.loads(c["baseline"])


def _base_income(c):
    b = _base(c)
    return b.get("weekly_income") or b.get("hourly_wage", 0) * b.get("weekly_hours", 0)


def _before(c):
    b = _base(c)
    return {"weekly_income": _base_income(c), "fixed": b["fixed_weekly_expenses"],
            "trips": b["weekly_muni_trips"], "cafe_spend": b["weekly_cafe_spend"],
            "savings_contrib": b["weekly_savings"], "weekly_hours": b.get("weekly_hours", 0),
            "employer": b.get("employer"), "needs_assistance": 0, "cohort": c["cohort"]}


def _balance(c, fare):
    return round(c["weekly_income"] - c["fixed"] - c["trips"] * fare - c["cafe_spend"] - c["savings_contrib"], 2)


def _indicators(cits, biz_ids, customers, fare, biz_rev, biz_labor):
    w = lambda f: round(sum(f(c) * c["cohort"] for c in cits), 2)  # noqa: E731
    transit_pct = [c["trips"] * fare / c["weekly_income"] * 100 for c in cits if c["weekly_income"] > 0]
    cafe = w(lambda c: c["cafe_spend"] if c["_id"] in customers else 0)
    fares = w(lambda c: c["trips"] * fare)
    return {
        "disposable_income_weekly": w(lambda c: _balance(c, fare)),
        "transport_cost_pct_income_avg": round(sum(transit_pct) / len(transit_pct), 2) if transit_pct else 0.0,
        "household_savings_weekly": w(lambda c: c["savings_contrib"]),
        "business_revenue_weekly": round(biz_rev, 2),
        "business_labor_expense_weekly": round(biz_labor, 2),
        "modeled_employment_hours_weekly": round(sum(c["weekly_hours"] for c in cits if c["employer"] in biz_ids), 2),
        "financial_hardship_count": sum(1 for c in cits if _balance(c, fare) < 0 or c["needs_assistance"]),
        "transit_fare_revenue_weekly": fares,
        "simulated_economic_activity_weekly": round(cafe + fares, 2),
    }


def _wellbeing(cits_after, base_by_id, fare, weighted=False):
    """Per modeled person by default (each of the N citizens counts equally). The cohort-weighted
    variant is reported separately: it is dominated by the 40-person customer cohorts, so one
    café employee (cohort 1) in hardship barely moves it, which reads as misleadingly healthy."""
    w = (lambda c: c["cohort"]) if weighted else (lambda c: 1)
    tot = sum(w(c) for c in cits_after) or 1
    s = 0.0
    for c in cits_after:
        b = base_by_id[c["_id"]]
        s += w(c) * (0.5 * (_balance(c, fare) >= 0) + 0.25 * (c["savings_contrib"] >= b["savings_contrib"])
                     + 0.25 * (not c["needs_assistance"]))
    return round(s / tot, 2)


def pulse(sim):
    pol = state.policy(sim)
    if not pol:
        return None
    fo, fn = pol["fare_old"], pol["fare_new"]
    raw = state.rows("SELECT * FROM citizens WHERE sim=? ORDER BY id", (sim,))
    bizs = state.rows("SELECT * FROM businesses WHERE sim=?", (sim,))
    ledger = state.rows("SELECT txn_id, period, actor, kind, status, effects FROM ledger WHERE sim=? "
                        "ORDER BY created_at", (sim,))
    events = state.rows("SELECT kind, actor, txn_id, period FROM events WHERE sim=? ORDER BY id", (sim,))
    try:
        rep = metrics.report(sim)
    except Exception:  # noqa: BLE001  (pulse must still render if a report precondition is missing)
        rep = None

    biz_ids = {b["id"] for b in bizs}
    # Customers of modeled businesses: graph.seed links SPENDS_AT when baseline café spend > 0.
    customers = {c["id"] for c in raw if _base(c).get("weekly_cafe_spend", 0) > 0}
    after = [{**c, "_id": c["id"]} for c in raw]
    before = [{**_before(c), "_id": c["id"]} for c in raw]
    base_by_id = {c["_id"]: c for c in before}
    b_rev = sum(json.loads(b["baseline"])["weekly_revenue"] for b in bizs)
    b_lab = sum(json.loads(b["baseline"])["weekly_labor_cost"] for b in bizs)

    ib = _indicators(before, biz_ids, customers, fo, b_rev, b_lab)
    ia = _indicators(after, biz_ids, customers, fn, sum(b["revenue"] for b in bizs), sum(b["labor"] for b in bizs))
    indicators = {k: {"before": ib[k], "after": ia[k]} for k in ib}

    hardship = [c["id"] for c in after if _balance(c, fn) < 0 or c["needs_assistance"]]

    # ── Evidence-linked alerts ───────────────────────────────────────────────
    by_actor = {}
    for t in ledger:
        if t["status"] == "applied":
            by_actor.setdefault(t["actor"], []).append(t["txn_id"])
    income_hits = {}
    for t in ledger:
        if t["status"] != "applied" or not t["effects"]:
            continue
        for cid, d in json.loads(t["effects"]).get("employee_income_delta", {}).items():
            income_hits.setdefault(cid, []).append(t["txn_id"])
    biz_ev = [e["txn_id"] for e in events if e["actor"] in biz_ids and e["kind"] in ("impact", "decision")]

    alerts = []
    for c in after:
        cid = c["id"]
        if cid in hardship:
            ev = sorted(set(by_actor.get(cid, []) + income_hits.get(cid, [])))
            alerts.append({"type": "hardship", "actor": cid,
                           "text": f"{c['name']} is in financial hardship (weekly balance ${_balance(c, fn):.2f}"
                                   f"{', requested assistance' if c['needs_assistance'] else ''}).",
                           "evidence_txn_ids": ev})
        if c["weekly_income"] < base_by_id[cid]["weekly_income"] - 0.005:
            alerts.append({"type": "income_fell", "actor": cid,
                           "text": f"{c['name']}'s weekly income fell from ${base_by_id[cid]['weekly_income']:,.2f} "
                                   f"to ${c['weekly_income']:,.2f}.",
                           "evidence_txn_ids": sorted(set(income_hits.get(cid, [])))})
    for b in bizs:
        margin = round(b["revenue"] - b["labor"] - b["other_costs"], 2)
        if margin < 0:
            alerts.append({"type": "business_margin_negative", "actor": b["id"],
                           "text": f"{b['name']} weekly margin is negative (${margin:,.2f}).",
                           "evidence_txn_ids": sorted(set(biz_ev + by_actor.get(b["id"], [])))})
    alerts = [a for a in alerts if a["evidence_txn_ids"]] + \
             [dict(a, text=a["text"] + " (baseline condition; no ledger transaction caused it)")
              for a in alerts if not a["evidence_txn_ids"]]

    return {
        "sim": sim,
        "period": max([t["period"] for t in ledger] or [0]),
        "policy": pol.get("summary"),
        "indicators": indicators,
        "definitions": {
            "disposable_income_weekly": "sum over citizens of (income - fixed - Muni trips*fare - café - savings contribution) x cohort",
            "transport_cost_pct_income_avg": "unweighted mean over modeled citizens of Muni trips*fare / weekly income, %",
            "household_savings_weekly": "sum of weekly savings contributions x cohort",
            "modeled_employment_hours_weekly": "sum of weekly_hours of modeled citizens employed by modeled businesses (not cohort-weighted)",
            "financial_hardship_count": "modeled citizens with weekly balance < 0 or needs_assistance",
            "transit_fare_revenue_weekly": "sum of Muni trips*fare x cohort (adult single-ride fare)",
            "simulated_economic_activity_weekly": ACTIVITY_DEF,
        },
        "hardship": {"count": len(hardship), "citizens": hardship},
        "wellbeing_index": {"value": _wellbeing(after, base_by_id, fn),
                            "before": _wellbeing(before, base_by_id, fo),
                            "cohort_weighted": {"value": _wellbeing(after, base_by_id, fn, True),
                                                "before": _wellbeing(before, base_by_id, fo, True)},
                            "components": [{"citizen": c["_id"], "solvent": _balance(c, fn) >= 0,
                                            "saving_as_before": c["savings_contrib"] >= base_by_id[c["_id"]]["savings_contrib"],
                                            "no_assistance": not c["needs_assistance"]} for c in after],
                            "formula": FORMULA, "limitations": LIMITATIONS},
        "alerts": alerts,
        "reconciliation_ok": rep["reconciliation"]["ok"] if rep else None,
    }
