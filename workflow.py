"""RIPPLE durable society workflow (Diagrid / Dapr Workflow).

Durability pattern adapted from diagridio/catalyst-quickstarts workflow/python
(crash_recovery_workflow + read-and-clear crash arming). RIPPLE logic written at
Durable Agents Hack Day, Dec 11 2026.

Period 1  citizen_decide_activity x N   citizens react to the fare change
Period 2  business_respond_activity      café reacts to the revenue its customers' decisions removed
Period 3  citizen_decide_activity x M   citizens the café's decision reached adapt
          analyst_activity               deterministic metrics + reconciliation
"""
import json
import logging
import os
from datetime import timedelta
from pathlib import Path

import yaml
from dapr.ext.workflow import DaprWorkflowContext, RetryPolicy, WorkflowActivityContext

import agents
import graph
import state
from engine import validate_business, validate_citizen, weekly_balance
from tracing import span

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ripple")
ROOT = Path(__file__).parent
RETRY = RetryPolicy(first_retry_interval=timedelta(seconds=2), max_number_of_attempts=3)


def load_md(path):
    text = Path(path).read_text()
    _, front, body = text.split("---", 2)
    return yaml.safe_load(front), body.strip()


def load_citizens():
    return [load_md(p)[0] for p in sorted((ROOT / "citizens").glob("*.md"))]


# ── Crash arming (read-and-clear, as in the Diagrid quickstart) ─────────────
_crash = None


def arm_crash(period, citizen):
    global _crash
    _crash = (period, citizen) if citizen else None


def _crash_now(period, cid):
    global _crash
    if _crash == (period, cid):
        _crash = None
        return True
    return False


# ── Activities ──────────────────────────────────────────────────────────────
def seed_activity(ctx: WorkflowActivityContext, inp: dict) -> dict:
    sim, pol = inp["sim"], inp["policy"]
    citizens = load_citizens()
    biz, _ = load_md(ROOT / "business" / "fogline.md")
    state.seed(sim, citizens, biz, pol)
    graph.seed(sim, citizens, biz, pol)
    with state.db() as c:
        state.event(c, sim, 0, "policy", "SFMTA", pol["summary"], f"{sim}:policy")
    log.info(f">>> [{sim}] SEEDED society: {len(citizens)} citizens + {biz['name']}")
    return {"citizens": [p["id"] for p in citizens]}


def _sync_citizen_graph(sim, period, cid, txn):
    graph.record_decision(sim, period, "Citizen", cid, txn["txn_id"],
                          txn["decision"].get("action", "rejected"), txn["status"])
    rev = txn["effects"].get("cafe_revenue_delta", 0)
    if rev:
        graph.record_impact(sim, txn["txn_id"], "Business", "fogline", "cafe_revenue", rev)
    graph.record_memory(sim, cid, txn["txn_id"], txn["decision"].get("reasoning", ""))


def _summary(txn, duplicate, meta=None):
    return {"citizen": txn["actor"], "txn_id": txn["txn_id"], "status": txn["status"],
            "action": txn["decision"].get("action"), "effects": txn["effects"],
            "duplicate_prevented": duplicate, "agent": (meta or txn["decision"].get("_meta"))}


def citizen_decide_activity(ctx: WorkflowActivityContext, inp: dict) -> dict:
    sim, period, cid = inp["sim"], inp["period"], inp["citizen"]
    txn_id = f"{sim}:p{period}:{cid}:transport-response"   # stable across every retry
    state.record_attempt(sim, period, cid, "citizen_decide", "started")
    log.info(f">>> [{sim}] P{period} CITIZEN {cid} deciding (pid {os.getpid()}) txn={txn_id}")

    with span("citizen_decide", sim, period=period, agent=cid, txn_id=txn_id) as sp:
        prior = state.existing_txn(txn_id)
        if prior:  # committed by an earlier attempt that crashed before Diagrid recorded it
            log.info(f">>> [{sim}] P{period} CITIZEN {cid} RECONCILED: {txn_id} already committed, "
                     f"NOT re-applying (no new model call)")
            state.record_attempt(sim, period, cid, "citizen_decide", "reconciled")
            if sp: sp.set_attribute("ripple.outcome", "reconciled")
            _sync_citizen_graph(sim, period, cid, prior)
            return _summary(prior, True)

        pol = state.policy(sim)
        c = state.citizen(sim, cid)
        _, identity = load_md(ROOT / "citizens" / f"{cid}.md")
        env = ("The Muni fare change is now in effect." if period == 1 else
               "Things changed since last week:\n" + "\n".join(
                   f"- {e['text']}" for e in state.rows(
                       "SELECT text FROM events WHERE sim=? AND period IN (2,3) AND actor IN ('fogline','City Hall')", (sim,))))
        conns = graph.connections(sim, cid)
        reason, action, meta = None, None, None
        for attempt in (1, 2):
            action, meta = agents.citizen_decide(
                identity + (f"\n\nYour previous proposal was rejected: {reason}" if reason else ""),
                c, state.memories(sim, cid), conns, pol, env, pol["fare_old"], pol["fare_new"])
            ok, reason, new = validate_citizen(c, action, pol["fare_new"])
            if ok:
                break
            with state.db() as db:
                state.event(db, sim, period, "rejected", cid,
                            f"{c['name']} proposed {action.action} - rejected: {reason}", f"{txn_id}:reject{attempt}")
            log.info(f">>> [{sim}] P{period} CITIZEN {cid} proposal REJECTED: {reason}")

        decision = {**action.model_dump(), "_meta": meta}
        customers = graph.customers_of(sim, "fogline")

        def apply(db):
            sets = ", ".join(f"{k}=?" for k in new)
            db.execute(f"UPDATE citizens SET {sets} WHERE sim=? AND id=?", (*new.values(), sim, cid))
            rev = round(action.cafe_spend_change * c["cohort"], 2) if cid in customers else 0
            if rev:
                db.execute("UPDATE businesses SET revenue=revenue+? WHERE sim=? AND id='fogline'", (rev, sim))
            text = (f"{c['name']} chose {action.action.replace('_', ' ')}"
                    + (f"; café spend {action.cafe_spend_change:+.0f}/wk" if action.cafe_spend_change else "")
                    + (f"; Muni trips {action.muni_trips_change:+d}/wk" if action.muni_trips_change else "")
                    + (f"; savings {action.savings_change:+.0f}/wk" if action.savings_change else ""))
            state.event(db, sim, period, "decision", cid, text, txn_id)
            if rev:
                state.event(db, sim, period, "impact", "fogline",
                            f"Fogline Café projected revenue {rev:+,.0f}/wk from {c['name']}'s cohort "
                            f"({c['cohort']} similar regulars)", txn_id)
            state.remember(db, sim, cid, period, f"Week {period}: {action.reasoning}", txn_id)
            return {"citizen": cid,
                    "delta": {"trips": action.muni_trips_change, "cafe_spend": action.cafe_spend_change,
                              "savings_contrib": action.savings_change},
                    "cafe_revenue_delta": rev, "needs_assistance": new["needs_assistance"]}

        status = "applied" if ok else "rejected"
        txn, dup = state.commit_txn(txn_id, sim, period, cid, "citizen_action", status, decision, apply)
        log.info(f">>> [{sim}] P{period} CITIZEN {cid} COMMITTED {status}: {action.action} "
                 f"effects={txn['effects']} ({meta['mode']})")
        if sp:
            sp.set_attribute("ripple.outcome", status)
            sp.set_attribute("ripple.action", action.action)
            tok = (meta.get("token_usage") or {}).get("total_tokens")
            if tok: sp.set_attribute("ripple.total_tokens", tok)
        _sync_citizen_graph(sim, period, cid, txn)

    if _crash_now(period, cid):
        log.warning(f">>> [{sim}] CRASH: killing worker AFTER {txn_id} was committed, "
                    f"BEFORE Diagrid recorded the activity")
        os._exit(1)
    state.record_attempt(sim, period, cid, "citizen_decide", "completed")
    return _summary(txn, dup, meta)


def business_respond_activity(ctx: WorkflowActivityContext, inp: dict) -> dict:
    sim, period = inp["sim"], 2
    txn_id = f"{sim}:p2:fogline:operations-response"
    state.record_attempt(sim, period, "fogline", "business_respond", "started")
    log.info(f">>> [{sim}] P2 BUSINESS fogline responding (pid {os.getpid()})")
    with span("business_respond", sim, period=period, agent="fogline", txn_id=txn_id) as sp:
        prior = state.existing_txn(txn_id)
        if prior:
            log.info(f">>> [{sim}] P2 BUSINESS RECONCILED: {txn_id} already committed")
            state.record_attempt(sim, period, "fogline", "business_respond", "reconciled")
            return {"txn_id": txn_id, "action": prior["decision"].get("action"),
                    "affected_citizens": prior["effects"].get("affected", []), "duplicate_prevented": True}

        biz = state.business(sim)
        base = json.loads(biz["baseline"])["weekly_revenue"]
        change = (biz["revenue"] - base) / base
        why = [e["text"] for e in state.rows(
            "SELECT text FROM events WHERE sim=? AND period=1 AND actor='fogline'", (sim,))]
        emp_ids = graph.employees_of(sim, "fogline")           # Cypher: WORKS_FOR
        customers = graph.customers_of(sim, "fogline")         # Cypher: SPENDS_AT
        employees = {e: {k: state.citizen(sim, e)[k] for k in ("name", "hourly_wage", "weekly_hours")}
                     for e in emp_ids}
        _, identity = load_md(ROOT / "business" / "fogline.md")
        reason = None
        for attempt in (1, 2):
            action, meta = agents.business_decide(
                identity + (f"\n\nYour previous choice was rejected: {reason}" if reason else ""),
                biz, change, employees, customers, why)
            ok, reason = validate_business(biz, action, employees)
            if ok:
                break
            with state.db() as db:
                state.event(db, sim, period, "rejected", "fogline",
                            f"Café proposed {action.action} - rejected: {reason}", f"{txn_id}:reject{attempt}")

        def apply(db):
            eff = {"affected": [], "employee_income_delta": {}, "employee_hours_delta": {}}
            a = action
            if a.action == "reduce_staff_hours":
                e = employees[a.employee_id]; d = round(e["hourly_wage"] * a.hours_change, 2)
                db.execute("UPDATE citizens SET weekly_hours=weekly_hours+?, weekly_income=weekly_income+? "
                           "WHERE sim=? AND id=?", (a.hours_change, d, sim, a.employee_id))
                db.execute("UPDATE businesses SET labor=labor+? WHERE sim=? AND id='fogline'", (d, sim))
                eff["employee_income_delta"][a.employee_id] = d
                eff["employee_hours_delta"][a.employee_id] = a.hours_change
                eff["affected"] = [a.employee_id]
                msg = f"Fogline Café cut {e['name']}'s hours by {-a.hours_change}/wk (income {d:+.0f}/wk)"
                state.event(db, sim, 2, "impact", "fogline", msg, txn_id)
                state.remember(db, sim, a.employee_id, 2, f"Week 2: {msg}. Owner said: {a.reasoning}", txn_id)
            elif a.action in ("raise_prices", "run_promotion"):
                if a.action == "raise_prices":
                    db.execute("UPDATE businesses SET price_change_pct=? WHERE sim=? AND id='fogline'",
                               (a.price_change_pct, sim))
                msg = (f"Fogline Café raised prices {a.price_change_pct:.1f}%" if a.action == "raise_prices"
                       else "Fogline Café started a regulars' promotion")
                state.event(db, sim, 2, "impact", "fogline", msg, txn_id)
                for cu in customers:
                    state.remember(db, sim, cu, 2, f"Week 2: {msg}.", txn_id)
                eff["affected"] = customers
            else:
                state.event(db, sim, 2, "decision", "fogline", "Fogline Café kept operations unchanged", txn_id)
            needy = [r["id"] for r in db.execute(
                "SELECT id FROM citizens WHERE sim=? AND needs_assistance=1", (sim,))]
            eff["affected"] = sorted(set(eff["affected"]) | set(needy))
            return eff

        txn, dup = state.commit_txn(txn_id, sim, 2, "fogline", "business_action",
                                    "applied" if ok else "rejected",
                                    {**action.model_dump(), "_meta": meta}, apply)
        graph.record_decision(sim, 2, "Business", "fogline", txn_id, action.action, txn["status"])
        for cid, d in txn["effects"].get("employee_income_delta", {}).items():
            graph.record_impact(sim, txn_id, "Citizen", cid, "income", d)
        log.info(f">>> [{sim}] P2 BUSINESS COMMITTED: {action.action} affected={txn['effects'].get('affected')} "
                 f"({meta['mode']})")
        if sp: sp.set_attribute("ripple.action", action.action)
    state.record_attempt(sim, period, "fogline", "business_respond", "completed")
    return {"txn_id": txn_id, "action": action.action, "reasoning": action.reasoning,
            "affected_citizens": txn["effects"].get("affected", []), "duplicate_prevented": dup, "agent": meta}


def policy_activity(ctx: WorkflowActivityContext, inp: dict) -> dict:
    """Apply an approved scenario policy at the start of a period, as one idempotent ledger
    transaction. Who it reaches is found through the Relate graph, not hardcoded."""
    import policies
    sim, period, pid, params = inp["sim"], inp["period"], inp["policy_id"], inp["parameters"]
    txn_id = f"{sim}:p{period}:policy:{pid}"
    state.record_attempt(sim, period, f"policy:{pid}", "policy_apply", "started")
    prior = state.existing_txn(txn_id)
    if prior:
        state.record_attempt(sim, period, f"policy:{pid}", "policy_apply", "reconciled")
        return {"txn_id": txn_id, "affected": prior["effects"].get("affected", []), "duplicate_prevented": True}
    with span("policy_apply", sim, period=period, agent=pid, txn_id=txn_id):
        if pid == "sf-minimum-wage":
            targets = graph.employees_of(sim, "fogline")            # Cypher: WORKS_FOR
        else:
            targets = [r["id"] for r in state.rows("SELECT id FROM citizens WHERE sim=?", (sim,))]
        rows = {t: state.citizen(sim, t) for t in targets}

        def apply(db):
            eff = {"policy": pid, "parameters": params, "employee_income_delta": {}, "income_delta": {},
                   "labor_delta": 0, "affected": []}
            if pid == "sf-minimum-wage":
                w = params.get("hourly_wage", params.get("min_wage"))
                for t, c in rows.items():
                    d = policies.apply_min_wage(c, w)
                    if d["weekly_income_delta"]:
                        db.execute("UPDATE citizens SET weekly_income=weekly_income+?, hourly_wage=? "
                                   "WHERE sim=? AND id=?", (d["weekly_income_delta"], d["hourly_wage_new"], sim, t))
                        eff["employee_income_delta"][t] = d["weekly_income_delta"]; eff["affected"].append(t)
                        state.remember(db, sim, t, period, f"Week {period}: minimum wage rose to ${w:.2f}/hr "
                                       f"(income {d['weekly_income_delta']:+.2f}/wk)", txn_id)
                eff["labor_delta"] = round(sum(eff["employee_income_delta"].values()), 2)
                if eff["labor_delta"]:
                    db.execute("UPDATE businesses SET labor=labor+? WHERE sim=? AND id='fogline'",
                               (eff["labor_delta"], sim))
                    state.event(db, sim, period, "impact", "fogline",
                                f"Minimum wage ${w:.2f}/hr raised Fogline Café labor cost "
                                f"{eff['labor_delta']:+.2f}/wk", txn_id)
                text = f"Scenario policy: SF minimum wage ${w:.2f}/hr (hypothetical; baseline $19.61)"
            elif pid in ("transit-subsidy", "transit-affordability"):
                amt = params["subsidy_weekly"]; thr = params.get("income_threshold_weekly", params.get("income_threshold"))
                for t, c in rows.items():
                    b = policies.transit_subsidy(c, amt, thr)
                    if b:
                        db.execute("UPDATE citizens SET weekly_income=weekly_income+? WHERE sim=? AND id=?",
                                   (b, sim, t))
                        eff["income_delta"][t] = b; eff["affected"].append(t)
                        state.remember(db, sim, t, period, f"Week {period}: began receiving a ${b:.2f}/wk "
                                       f"transit subsidy", txn_id)
                text = (f"Scenario policy: ${amt:.2f}/wk transit subsidy for households under "
                        f"${thr:,.0f}/wk income (hypothetical)")
            else:
                raise ValueError(f"unsupported scenario policy {pid}")
            state.event(db, sim, period, "policy", "City Hall", text, txn_id)
            return eff

        txn, dup = state.commit_txn(txn_id, sim, period, f"policy:{pid}", "policy", "applied",
                                    {"policy_id": pid, "parameters": params}, apply)
        graph.q("MERGE (p:Policy {id:$id}) SET p.name=$n",
                {"id": f"{sim}:policy:{pid}", "n": pid.replace("-", " ").title()})
        for t, d in {**txn["effects"]["employee_income_delta"], **txn["effects"]["income_delta"]}.items():
            graph.record_decision(sim, period, "Policy", f"policy:{pid}", txn_id, f"apply {pid}", "applied")
            graph.record_impact(sim, txn_id, "Citizen", t, "income", d)
    log.info(f">>> [{sim}] P{period} POLICY {pid} applied: affected={txn['effects']['affected']}")
    state.record_attempt(sim, period, f"policy:{pid}", "policy_apply", "completed")
    return {"txn_id": txn_id, "affected": txn["effects"]["affected"], "duplicate_prevented": dup}


def analyst_activity(ctx: WorkflowActivityContext, inp: dict) -> dict:
    """Deterministic impact analysis. No model is allowed to produce these numbers."""
    sim = inp["sim"]
    import metrics
    rep = metrics.report(sim)
    with state.db() as db:
        state.event(db, sim, 3, "report", "analyst",
                    f"Impact report: {rep['citizens_changed_transport']} citizens changed transport; "
                    f"café revenue {rep['business_revenue_change']:+,.0f}/wk; ledger reconciles: "
                    f"{rep['reconciliation']['ok']}", f"{sim}:report")
    log.info(f">>> [{sim}] P3 ANALYST report: reconciles={rep['reconciliation']['ok']}")
    return rep


# ── Workflow ────────────────────────────────────────────────────────────────
def ripple_workflow(ctx: DaprWorkflowContext, inp: dict):
    sim = ctx.instance_id
    seeded = yield ctx.call_activity(seed_activity, input={"sim": sim, "policy": inp["policy"]})

    p1 = []
    for cid in seeded["citizens"]:
        r = yield ctx.call_activity(citizen_decide_activity, retry_policy=RETRY,
                                    input={"sim": sim, "period": 1, "citizen": cid})
        p1.append(r)

    scenario = inp.get("scenario", [])
    policy_results = []
    for pol in [x for x in scenario if x["period"] == 2]:
        policy_results.append((yield ctx.call_activity(policy_activity, retry_policy=RETRY,
                                                       input={"sim": sim, **pol})))

    biz = yield ctx.call_activity(business_respond_activity, retry_policy=RETRY, input={"sim": sim})

    affected = set(biz["affected_citizens"]) | {a for r in policy_results for a in r["affected"]}
    for pol in [x for x in scenario if x["period"] == 3]:
        r = yield ctx.call_activity(policy_activity, retry_policy=RETRY, input={"sim": sim, **pol})
        policy_results.append(r); affected |= set(r["affected"])

    p3 = []
    for cid in sorted(affected):
        r = yield ctx.call_activity(citizen_decide_activity, retry_policy=RETRY,
                                    input={"sim": sim, "period": 3, "citizen": cid})
        p3.append(r)

    report = yield ctx.call_activity(analyst_activity, input={"sim": sim})
    return {"sim": sim, "periods_completed": 3, "period1": p1, "period2": biz, "policies": policy_results,
            "period3": p3, "report": report}
