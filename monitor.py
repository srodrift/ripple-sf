"""Society Health Monitor: transparent, threshold-based checks on recorded state.

Each alert carries baseline, current value, change, the threshold it breached,
the ledger transactions behind it, and the policies that contributed (found by
walking the Relate graph from the affected entity back to Policy nodes).
recommend() hands the alerts to the Policymaker agent, which may only propose;
a human approves, rejects or edits, and an approved intervention runs as a new
simulation branch so no history is rewritten.
"""
import json

import graph
import metrics
import state

THRESHOLDS = {   # configurable; documented in the UI
    "household_balance_min": 0.0,          # weekly balance below this = hardship
    "transit_share_max": 0.10,             # transit cost / income above this = affordability problem
    "business_margin_min": 0.0,            # weekly margin below this = business pressure
    "income_drop_max_pct": 5.0,            # income fall larger than this % = employment shock
    "wellbeing_min": 0.85,                 # pulse well-being index floor
}


def contributing_policies(sim, entity_key, label="Citizen"):
    rows = graph.q(f"MATCH (p:Policy)-[:MADE_DECISION]->(:Decision)-[:RESULTED_IN]->(:Impact)-[:AFFECTED]->"
                   f"(x:{label} {{id:$x}}) RETURN DISTINCT p.name AS policy", {"x": f"{sim}:{entity_key}"})
    pol = state.policy(sim) or {}
    names = [r["policy"] for r in rows]
    return names + [f"Fare: {pol.get('summary', '')}"]


def evaluate(sim, thresholds=None):
    t = {**THRESHOLDS, **(thresholds or {})}
    pol = state.policy(sim)
    if not pol:
        return {"sim": sim, "exists": False}
    fare = pol["fare_new"]
    rep = metrics.report(sim)
    cits = state.rows("SELECT * FROM citizens WHERE sim=?", (sim,))
    biz = state.business(sim)
    ledger = state.rows("SELECT txn_id, actor, effects FROM ledger WHERE sim=?", (sim,))

    def evidence(cid):
        out = []
        for r in ledger:
            e = r["effects"] or ""
            if r["actor"] == cid or f'"{cid}"' in e:
                out.append(r["txn_id"])
        return out

    alerts = []
    for c in cits:
        b = json.loads(c["baseline"])
        base_inc = b.get("weekly_income") or b["hourly_wage"] * b["weekly_hours"]
        bal = rep["weekly_balance"][c["id"]]
        base_bal = round(base_inc - b["fixed_weekly_expenses"] - b["weekly_muni_trips"] * pol["fare_old"]
                         - b["weekly_cafe_spend"] - b["weekly_savings"], 2)
        if bal < t["household_balance_min"] or c["needs_assistance"]:
            alerts.append({"type": "household_hardship", "entity": c["id"], "name": c["name"],
                           "metric": "weekly balance", "baseline": base_bal, "current": bal,
                           "change": round(bal - base_bal, 2), "threshold": t["household_balance_min"],
                           "evidence_txn_ids": evidence(c["id"]),
                           "contributing_policies": contributing_policies(sim, c["id"])})
        share = (c["trips"] * fare) / c["weekly_income"] if c["weekly_income"] else 0
        base_share = (b["weekly_muni_trips"] * pol["fare_old"]) / base_inc if base_inc else 0
        if share > t["transit_share_max"]:
            alerts.append({"type": "transit_affordability", "entity": c["id"], "name": c["name"],
                           "metric": "transit cost share of income", "baseline": round(base_share, 4),
                           "current": round(share, 4), "change": round(share - base_share, 4),
                           "threshold": t["transit_share_max"], "evidence_txn_ids": evidence(c["id"]),
                           "contributing_policies": [f"Fare: {pol['summary']}"]})
        drop = (base_inc - c["weekly_income"]) / base_inc * 100 if base_inc else 0
        if drop > t["income_drop_max_pct"]:
            alerts.append({"type": "employment_shock", "entity": c["id"], "name": c["name"],
                           "metric": "weekly income", "baseline": round(base_inc, 2),
                           "current": c["weekly_income"], "change": round(c["weekly_income"] - base_inc, 2),
                           "threshold": f"-{t['income_drop_max_pct']}%", "evidence_txn_ids": evidence(c["id"]),
                           "contributing_policies": contributing_policies(sim, c["id"])})
    if biz:
        base = json.loads(biz["baseline"])
        margin = round(biz["revenue"] - biz["labor"] - biz["other_costs"], 2)
        base_margin = round(base["weekly_revenue"] - base["weekly_labor_cost"] - base["weekly_other_costs"], 2)
        if margin < t["business_margin_min"]:
            alerts.append({"type": "business_pressure", "entity": biz["id"], "name": biz["name"],
                           "metric": "weekly margin", "baseline": base_margin, "current": margin,
                           "change": round(margin - base_margin, 2), "threshold": t["business_margin_min"],
                           "evidence_txn_ids": [r["txn_id"] for r in ledger if '"cafe_revenue_delta": -' in (r["effects"] or "")
                                                or r["actor"] in ("fogline", "policy:sf-minimum-wage")],
                           "contributing_policies": contributing_policies(sim, biz["id"], "Business") + [
                               f"{r['actor'].split(':', 1)[1]} (labor cost {json.loads(r['effects']).get('labor_delta', 0):+.2f}/wk)"
                               for r in ledger if r["actor"].startswith("policy:")
                               and json.loads(r["effects"] or "{}").get("labor_delta")]})
    try:
        import pulse
        wb = pulse.pulse(sim)["wellbeing_index"]
        if wb["value"] < t["wellbeing_min"]:
            alerts.append({"type": "wellbeing", "entity": "society", "name": "Society", "metric": "well-being index",
                           "baseline": wb["before"], "current": wb["value"], "change": round(wb["value"] - wb["before"], 3),
                           "threshold": t["wellbeing_min"], "formula": wb["formula"], "evidence_txn_ids": [],
                           "contributing_policies": [f"Fare: {pol['summary']}"]})
    except Exception:  # noqa: BLE001
        pass
    return {"sim": sim, "policy": pol, "thresholds": t, "alerts": alerts, "healthy": not alerts}


def recommend(sim, thresholds=None):
    """Send the alerts to the Policymaker agent; it may only PROPOSE a corrective scenario."""
    import policymaker
    ev = evaluate(sim, thresholds)
    if ev.get("healthy"):
        return {"monitor": ev, "proposal": None, "note": "No thresholds breached; no intervention suggested."}
    summary = "; ".join(f"{a['name']}: {a['metric']} {a['baseline']} -> {a['current']} "
                        f"(policies: {', '.join(a['contributing_policies'])})" for a in ev["alerts"][:6])
    text = (f"The Society Health Monitor reports these recorded problems under the policy "
            f"'{ev['policy']['summary']}': {summary}. Propose ONE corrective scenario using only "
            f"supported levers (Muni fare level, SF minimum wage, targeted transit subsidy). "
            f"Do not claim it is the correct real-world decision.")
    return {"monitor": ev, "proposal": policymaker.propose(text), "requires_human_approval": True}
