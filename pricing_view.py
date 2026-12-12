"""Read-only projection of v2 ledger into a city snapshot. No inferred physical trips."""
from pathlib import Path
import yaml
import pricing_state as ps

ROOT=Path(__file__).resolve().parent
def profile(cid):
    text=(ROOT/"citizens"/(cid+".md")).read_text()
    _,front,body=text.split("---",2)
    return yaml.safe_load(front),body.strip()

def build(run,online=False,status=None,edges=None):
    ev=ps.evidence(run)
    if not ev:
        return dict(id=run,exists=False,worker_online=online,workflow_status=status,
                    simulation_phase="failed" if status in ("FAILED","TERMINATED") else "starting",weeks_total=6)
    doc=ev["document"];cfg=ev["config"];e=ps.economy(doc);ledger=ev["ledger"];weeks=doc["weeks"]
    profiles={cid:profile(cid) for cid in ("daniel","leo","maya","priya","ruth","tomas")}
    name=lambda cid:profiles[cid][0]["name"]
    citizens=[];balances={}
    events=[dict(id="seed",period=0,kind="policy",actor="City Hall",
                 text=f"Hypothetical scenario: Muni USD {cfg['fare']/100:.2f}; minimum wage USD {cfg['wage']/100:.2f}/hr.",
                 txn_id=None)]
    for cid,(b,identity) in profiles.items():
        ds=[t for t in ledger if t["actor"]==cid]
        if cid in ps.EMPLOYEES:
            p=ps.budget_context(doc,cfg,cid)
            income,fixed,trips,savings,spend=p["income"],p["fixed"],p["trips"],p["savings"],0
            hours=p["hours"];wage=max(cfg["wage"],p["base_wage"]);need=bool(p.get("needs_assistance") or p["balance"]<0)
        else:
            c=next(x for x in e.customers if x.id==cid)
            last=next((t for t in reversed(ds) if t["kind"]=="purchase"),None)
            spend=last["effects"]["purchase"]["spend"] if last else c.baseline_units*500
            income,fixed,trips,savings=c.income,c.fixed,c.trips,c.savings
            hours=0;wage=0;need=income-fixed-trips*cfg["fare"]-savings-spend<0
        balances[cid]=(income-fixed-trips*cfg["fare"]-savings-spend)/100
        citizens.append(dict(id=cid,name=b["name"],baseline=b,identity_md=identity,neighborhood=b["neighborhood"],employer=b["employer"],
             weekly_income=income/100,fixed=fixed/100,trips=trips,cafe_spend=spend/100,savings_contrib=savings/100,
             savings_balance=b["savings_balance"],weekly_hours=hours,hourly_wage=wage/100,cohort=b["cohort_size"],
             needs_assistance=int(need),decisions=ds,memories=[t["decision"].get("reasoning","") for t in ds if t["decision"].get("reasoning")],connections=[]))
    for t in ledger:
        k=t["kind"];p=t["period"];a=t["actor"];fx=t["effects"];tid=t["txn_id"]
        if k=="purchase":
            r=fx["purchase"];txt=f"{name(a)} committed {r['units']} modeled purchases/person at USD {r['price']/100:.2f}; weekly spend USD {r['spend']/100:.2f}."
            kind="decision"
        elif k=="budget":
            r=fx["budget"];txt=f"{name(a)} reassessed the household budget: weekly balance USD {r['balance']/100:.2f}"+("; assistance requested." if r["needs_assistance"] else ".")
            kind="decision"
        elif k=="settlement":
            r=fx["settlement"];txt=f"Fogline settled week {p}: revenue USD {r['revenue']/100:,.2f}; profit USD {r['margin']/100:,.2f}; reserves USD {r['cash']/100:,.2f}."
            if r["closed"]:txt+=" Closure rule triggered."
            kind="report"
        else:
            txt=f"Fogline chose {t['decision']['strategy']['action'].replace('_',' ')} for week {fx['effective_week']}; posted price USD {fx['price_before']/100:.2f} to USD {fx['price_after']/100:.2f}."
            kind="decision"
        events.append(dict(id=tid,period=p,kind=kind,actor=a,text=txt,txn_id=tid,at=t["created_at"]))
        if k=="strategy":
            for cid in ps.EMPLOYEES:
                cut=fx["hours_before"][cid]-fx["hours_after"][cid]
                if cut:events.append(dict(id=tid+":"+cid,period=p,kind="impact",actor="fogline",
                    text=f"Fogline Café cut {name(cid)}'s hours by {cut}/wk, effective week {p+1}.",txn_id=tid,at=t["created_at"]))
    last=weeks[-1] if weeks else None
    revenue=last["revenue"]/100 if last else 9000
    labor=last["labor"]/100 if last else 4200
    other=(last["fixed_cost"]+last["variable_cost"])/100 if last else 4100
    phase="completed" if status=="COMPLETED" and doc["stage"]=="complete" else "failed" if status in ("FAILED","TERMINATED") else "running" if online and status=="RUNNING" else "starting" if online else "interrupted"
    r=ev["reconciliation"]
    graph=[dict(x,source=name(x["source"]) if x["source"] in profiles else x["source"]) for x in (edges or [])]
    return dict(id=run,exists=True,worker_online=online,workflow_status=status or "UNCONFIRMED",simulation_phase=phase,weeks_total=6,
        citizens=citizens,business=dict(name="Fogline Café",neighborhood="Mission",revenue=revenue,labor=labor,other_costs=other,
           baseline=dict(weekly_revenue=9000,weekly_labor_cost=4200,weekly_other_costs=4100)),
        policy=dict(category="hypothetical",fare_old=2.85,fare_new=cfg["fare"]/100,summary=events[0]["text"]),
        events=events,attempts=ev["attempts"],ledger_count=len(ledger),
        metrics=dict(periods_completed=len(weeks),business_revenue_weekly=dict(before=9000,after=revenue),business_revenue_change=revenue-9000,
           weekly_balance=balances,transactions_applied=len(ledger),transactions_rejected=0,duplicate_effects=0 if r["ok"] else None,reconciliation=r),
        graph=graph,graph_cached=False,graph_available=edges is not None,chains=[],policies=[],
        recovered=any(a["outcome"]=="reconciled" for a in ev["attempts"]),pricing=ev)
