"""Real CrewAI decisions. Deterministic caps and ledger validation remain authoritative."""
import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field
import agents
import pricing_state as ps
import pricing_graph as pg
from pricing_engine import Strategy, demand, effective_price, budget
ROOT=Path(__file__).resolve().parent

class PurchaseChoice(BaseModel):
    units:int=Field(ge=0)
    reasoning:str=Field(min_length=1,max_length=500)

class BudgetChoice(BaseModel):
    trip_cut:int=Field(ge=0)
    savings_cut:int=Field(ge=0)
    request_assistance:bool
    reasoning:str=Field(min_length=1,max_length=500)

class BusinessChoice(BaseModel):
    action:Literal["maintain","increase","discount","reduce_hours","accept_lower_margin"]
    price_pct:int=0
    discount_pct:int=0
    targets:list[str]=Field(default_factory=list)
    employee:str=""
    hours_cut:int=0
    reasoning:str=Field(min_length=1,max_length=500)

def identity(actor):
    p=ROOT/("business/fogline.md" if actor=="fogline" else f"citizens/{actor}.md")
    return p.read_text()

def choose(run,week,actor,kind,snapshot):
    if agents.test_mode():raise RuntimeError("autonomous pricing requires real CrewAI; test mode is not allowed")
    doc=snapshot["document"];cfg=snapshot["config"];e=ps.economy(doc)
    if kind=="strategy" and week==1 and cfg["recovery_test"]:
        return {"action":"increase","strategy":{"action":"increase","price_pct":5},
                "reasoning":"Human-approved 5% price increase for the explicit recovery experiment.",
                "_meta":{"mode":"human-approved-recovery-test"}}
    if kind=="settlement":return {"action":"settle","reasoning":"Deterministic weekly accounting.","_meta":{"mode":"deterministic"}}
    if kind=="purchase":
        c=next(c for c in e.customers if c.id==actor);p=effective_price(e,c);cap,aff=demand(c,cfg["fare"],p)
        context={"profile":vars(c),"fare_cents":cfg["fare"],"price_cents":p,"available_cents":budget(c,cfg["fare"]),"max_units":cap,"affordability_cap":aff,"relationships":pg.connections(run,actor)}
        schema=PurchaseChoice;task="Choose integer weekly purchase units from zero to max_units. Explain your actual choice and alternatives; do not invent a physical trip."
    elif kind=="budget":
        context=ps.budget_context(doc,cfg,actor);context["relationships"]=pg.connections(run,actor)
        schema=BudgetChoice;task="All money is cents. Choose discretionary trip cuts up to discretionary and savings cuts up to savings. If budget remains negative, explicitly request assistance; no subsidy is automatically provided."
    else:
        context={"last_week":doc["weeks"][-1],"current_price_cents":e.price,"cash_cents":e.cash,"remaining_hours":{"maya":e.maya_hours,"tomas":e.tomas_hours},
                 "customers":pg.participants(run)[0],"employees":pg.participants(run)[1]}
        schema=BusinessChoice;task="Choose one strategy for next week. Increase 1–5 percent; discount 1–25 percent for named customer IDs; reduce_hours 1–10 for an existing employee with enough hours; maintain or accept_lower_margin otherwise. Consider lost customers and cash reserve."
    history=[{"week":t["period"],"decision":t["decision"],"effects":t["effects"]} for t in (ps.evidence(run) or {}).get("ledger",[]) if t["actor"]==actor][-3:]
    rejection=""
    for _ in range(2):
        proposal,meta=agents._run_crew(f"Pricing simulation agent: {actor}","Make an affordable, coherent economic decision.",identity(actor),
             f"Week {week}. {task}\nContext (integer cents): {json.dumps(context)}\nYour prior committed decisions: {json.dumps(history)}\nValidation feedback: {rejection}",schema)
        v=proposal.model_dump();reason=v.pop("reasoning")
        if kind=="strategy":
            decision={"action":v["action"],"strategy":v,"reasoning":reason,"_meta":meta}
        else:
            action=("purchase" if v["units"] else "stop_purchasing") if kind=="purchase" else ("request_assistance" if v["request_assistance"] else "reassess_budget")
            decision=dict(v,action=action,reasoning=reason,_meta=meta)
        try:
            ps.transition(doc,cfg,week,actor,kind,decision)
            return decision
        except ValueError as exc:rejection=str(exc)
    raise ValueError("two agent proposals rejected: "+rejection)
