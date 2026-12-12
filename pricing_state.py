"""Versioned pricing ledger; independent of the original simulation database."""
import json
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path
from pricing_engine import (CUSTOMERS, Customer, Economy, Strategy, BASE_WAGE,
                            WEEKS, check_int, purchase, settle, apply_strategy)

DB = os.getenv("RIPPLE_PRICING_DB", str(Path(__file__).resolve().with_name("pricing-v2.db")))
RUN_RE = re.compile(r"pricing-v2-[a-zA-Z0-9-]{1,80}\Z")
EMPLOYEES = {
    "maya": {"fixed":56000,"trips":10,"discretionary":3,"savings":4000,"base_wage":1961},
    "tomas":{"fixed":72000,"trips":12,"discretionary":2,"savings":6000,"base_wage":2400},
}

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"), allow_nan=False)

def clean(x):
    return json.loads(canonical(x))

def validate_id(run):
    if not isinstance(run,str) or not RUN_RE.fullmatch(run):
        raise ValueError("expected pricing-v2-<unique id>")

def normalize(config):
    if not isinstance(config,dict) or set(config)-{"fare","wage","cash","profiles","recovery_test"}:
        raise ValueError("unknown configuration")
    fare=config.get("fare",500);wage=config.get("wage",2500);cash=config.get("cash",300000)
    check_int(fare,0,600,"fare");check_int(wage,BASE_WAGE,3000,"wage");check_int(cash,1,10000000,"cash")
    p=config.get("profiles",{})
    if not isinstance(p,dict) or set(p)-{c.id for c in CUSTOMERS}:raise ValueError("unknown profile")
    profiles={}
    for c in CUSTOMERS:
        x=p.get(c.id,{})
        if not isinstance(x,dict) or set(x)-{"elasticity","loyalty"}:raise ValueError("unknown assumption")
        elasticity=x.get("elasticity",c.elasticity);loyalty=x.get("loyalty",c.loyalty)
        check_int(elasticity,0,500,"elasticity");check_int(loyalty,0,100,"loyalty")
        profiles[c.id]={"elasticity":elasticity,"loyalty":loyalty}
    recovery=config.get("recovery_test",False)
    if type(recovery) is not bool:raise ValueError("recovery_test must be boolean")
    return dict(fare=fare,wage=wage,cash=cash,profiles=profiles,recovery_test=recovery)

def initial(config):
    e=Economy(customers=tuple(replace(c,**config["profiles"][c.id]) for c in CUSTOMERS),cash=config["cash"])
    return clean({"economy":asdict(e),"employees":EMPLOYEES,"week":1,"stage":"purchases",
                  "purchases":{},"budgets":{},"weeks":[]})

def economy(doc):
    v=dict(doc["economy"])
    v["customers"]=tuple(Customer(**c) for c in v["customers"])
    v["discount_targets"]=tuple(v["discount_targets"])
    return Economy(**v)

def budget_context(doc,cfg,cid):
    e=economy(doc);p=doc["employees"][cid]
    hours=getattr(e,cid+"_hours");income=hours*max(cfg["wage"],p["base_wage"])
    return dict(p,hours=hours,income=income,fare=cfg["fare"],
                balance=income-p["fixed"]-p["trips"]*cfg["fare"]-p["savings"])

def transition(doc,cfg,week,actor,kind,decision):
    """Pure transition. Invalid proposals do not mutate anything."""
    doc=clean(doc);e=economy(doc)
    if doc["week"]!=week or doc["stage"]=="complete":raise ValueError("wrong week or closed run")
    if kind=="purchase":
        if doc["stage"]!="purchases" or actor in doc["purchases"]:raise ValueError("invalid purchase stage")
        c=next((c for c in e.customers if c.id==actor),None)
        if c is None:raise ValueError("unknown customer")
        after,row=purchase(e,c,cfg["fare"],decision["units"])
        prev_price=doc["weeks"][-1]["customers"] if doc["weeks"] else []
        previous=next((r["spend"] for r in prev_price if r["id"]==actor),c.baseline_units*500)
        doc["economy"]=asdict(replace(e,customers=tuple(after if x.id==actor else x for x in e.customers)))
        doc["purchases"][actor]=row
        effects={"purchase":row,"delta":{"cafe_spend":(row["spend"]-previous)/100}}
    elif kind=="budget":
        if doc["stage"]!="purchases" or actor not in EMPLOYEES or actor in doc["budgets"]:raise ValueError("invalid employee budget stage")
        before=budget_context(doc,cfg,actor)
        cut=decision["trip_cut"];saving=decision["savings_cut"];help_=decision["request_assistance"]
        check_int(cut,0,before["discretionary"],"trip cut")
        check_int(saving,0,before["savings"],"savings cut")
        if type(help_) is not bool:raise ValueError("assistance flag")
        p=doc["employees"][actor]
        p["trips"]-=cut;p["discretionary"]-=cut;p["savings"]-=saving
        after=budget_context(doc,cfg,actor)
        if after["balance"]<0 and not help_:raise ValueError("unfunded budget; explicitly request assistance")
        after["needs_assistance"]=help_
        p["needs_assistance"]=help_
        doc["budgets"][actor]=after
        effects={"budget":after,"delta":{"trips":-cut,"savings_contrib":-saving/100}}
    elif kind=="settlement":
        if actor!="fogline" or doc["stage"]!="purchases" or set(doc["purchases"])!={c.id for c in e.customers} or set(doc["budgets"])!=set(EMPLOYEES):
            raise ValueError("cannot settle until all six decisions commit")
        rows=[doc["purchases"][c.id] for c in e.customers]
        updated,metrics=settle(e,rows,cfg["wage"])
        row=dict(metrics,week=week,price=e.price,discount_pct=e.discount_pct,
                 discount_targets=e.discount_targets,customers=rows,employees=doc["budgets"])
        doc["economy"]=asdict(updated);doc["weeks"].append(row)
        doc["stage"]="complete" if updated.closed or week==WEEKS else "strategy"
        effects={"settlement":row}
    elif kind=="strategy":
        if actor!="fogline" or doc["stage"]!="strategy":raise ValueError("invalid strategy stage")
        s=Strategy(**decision["strategy"])
        updated=apply_strategy(e,s)
        effects={"price_before":e.price,"price_after":updated.price,
                 "hours_before":{"maya":e.maya_hours,"tomas":e.tomas_hours},
                 "hours_after":{"maya":updated.maya_hours,"tomas":updated.tomas_hours},
                 "discount_pct":updated.discount_pct,"discount_targets":updated.discount_targets,
                 "effective_week":week+1}
        doc["economy"]=asdict(updated);doc["week"]=week+1;doc["stage"]="purchases";doc["purchases"]={};doc["budgets"]={}
    else:raise ValueError("unknown pricing transaction")
    return clean(doc),clean(effects)

@contextmanager
def db():
    c=sqlite3.connect(DB,timeout=30,isolation_level=None)
    c.row_factory=sqlite3.Row
    try:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS pricing_runs(id TEXT PRIMARY KEY,config TEXT NOT NULL,
          document TEXT NOT NULL,revision INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS pricing_txns(txn_id TEXT PRIMARY KEY,run TEXT NOT NULL,
          revision INTEGER NOT NULL,period INTEGER NOT NULL,actor TEXT NOT NULL,kind TEXT NOT NULL,
          decision TEXT NOT NULL,effects TEXT NOT NULL,pid INTEGER NOT NULL,created_at REAL NOT NULL,
          UNIQUE(run,revision));
        CREATE TABLE IF NOT EXISTS pricing_attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,
          run TEXT,period INTEGER,actor TEXT,activity TEXT,outcome TEXT,pid INTEGER,at REAL);
        """)
        yield c
    finally:c.close()

def seed(run,config):
    validate_id(run);cfg=normalize(config);doc=initial(cfg)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT config FROM pricing_runs WHERE id=?",(run,)).fetchone()
        if old and old["config"]!=canonical(cfg):raise ValueError("run ID already seeded with other inputs")
        c.execute("INSERT OR IGNORE INTO pricing_runs VALUES (?,?,?,0)",(run,canonical(cfg),canonical(doc)))
        c.execute("COMMIT")
    return get_run(run)

def get_run(run):
    validate_id(run)
    with db() as c:
        r=c.execute("SELECT * FROM pricing_runs WHERE id=?",(run,)).fetchone()
    if not r:return None
    return {"id":run,"config":json.loads(r["config"]),"document":json.loads(r["document"]),"revision":r["revision"]}

def txn_id(run,week,actor,kind):
    validate_id(run)
    return f"{run}:w{week}:{actor}:{kind}"

def decode(row):
    if row is None:return None
    v=dict(row);v["decision"]=json.loads(v["decision"]);v["effects"]=json.loads(v["effects"]);v["status"]="applied";return v

def existing(run,week,actor,kind):
    with db() as c:return decode(c.execute("SELECT * FROM pricing_txns WHERE txn_id=?",(txn_id(run,week,actor,kind),)).fetchone())

def commit(run,week,actor,kind,decision,expected_revision=None):
    """Economic mutation and its immutable evidence commit in one transaction."""
    tid=txn_id(run,week,actor,kind)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        prior=c.execute("SELECT * FROM pricing_txns WHERE txn_id=?",(tid,)).fetchone()
        if prior:
            c.execute("ROLLBACK");return decode(prior),True
        r=c.execute("SELECT * FROM pricing_runs WHERE id=?",(run,)).fetchone()
        if r is None:raise ValueError("run not seeded")
        if expected_revision is not None and expected_revision!=r["revision"]:raise RuntimeError("stale proposal; retry activity")
        updated,effects=transition(json.loads(r["document"]),json.loads(r["config"]),week,actor,kind,decision)
        rev=r["revision"]+1
        c.execute("UPDATE pricing_runs SET document=?,revision=? WHERE id=?",(canonical(updated),rev,run))
        c.execute("INSERT INTO pricing_txns VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (tid,run,rev,week,actor,kind,canonical(decision),canonical(effects),os.getpid(),time.time()))
        row=c.execute("SELECT * FROM pricing_txns WHERE txn_id=?",(tid,)).fetchone()
        c.execute("COMMIT")
        return decode(row),False

def attempt(run,week,actor,kind,outcome):
    with db() as c:c.execute("INSERT INTO pricing_attempts(run,period,actor,activity,outcome,pid,at) VALUES (?,?,?,?,?,?,?)",
                             (run,week,actor,"pricing_"+kind,outcome,os.getpid(),time.time()))

def evidence(run):
    validate_id(run)
    with db() as c:
        c.execute("BEGIN")
        r=c.execute("SELECT * FROM pricing_runs WHERE id=?",(run,)).fetchone()
        if r is None:return None
        rows=[decode(x) for x in c.execute("SELECT * FROM pricing_txns WHERE run=? ORDER BY revision",(run,))]
        attempts=[dict(x) for x in c.execute("SELECT * FROM pricing_attempts WHERE run=? ORDER BY id",(run,))]
        c.execute("COMMIT")
    cfg=json.loads(r["config"]);actual=json.loads(r["document"]);expected=initial(cfg);errors=[]
    try:
        for i,t in enumerate(rows,1):
            if t["revision"]!=i or t["txn_id"]!=txn_id(run,t["period"],t["actor"],t["kind"]):raise ValueError("transaction order or ID mismatch")
            expected,eff=transition(expected,cfg,t["period"],t["actor"],t["kind"],t["decision"])
            if canonical(eff)!=canonical(t["effects"]):raise ValueError("effects differ from replay")
        if canonical(expected)!=canonical(actual) or r["revision"]!=len(rows):raise ValueError("snapshot differs from replay")
    except (ValueError,KeyError,TypeError,RuntimeError) as e:errors.append(str(e))
    return {"schema":"pricing-v2-evidence-v1","id":run,"config":cfg,"document":actual,"ledger":rows,"attempts":attempts,
            "reconciliation":{"ok":not errors,"errors":errors,"ledger_entries":len(rows),
                              "unique_transaction_ids":len({t["txn_id"] for t in rows})}}
