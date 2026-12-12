"""Separate, versioned Diagrid/Dapr workflow. No existing workflow definition is modified."""
import os
from datetime import timedelta
from dapr.ext.workflow import DaprWorkflowContext, RetryPolicy, WorkflowActivityContext
import pricing_state as ps
import pricing_graph as pg
import pricing_agents as pa

RETRY=RetryPolicy(first_retry_interval=timedelta(seconds=2),max_number_of_attempts=3)

def pricing_seed_activity(ctx:WorkflowActivityContext,inp):
    run=inp["run"];snapshot=ps.seed(run,inp["config"])
    cids=[c.id for c in ps.economy(snapshot["document"]).customers];employees=sorted(ps.EMPLOYEES)
    pg.seed(run,cids,employees)
    customers,staff=pg.participants(run)
    if customers!=sorted(cids) or staff!=employees:raise RuntimeError("Relate participant projection incomplete")
    return {"customers":customers,"employees":staff}

def pricing_transaction_activity(ctx:WorkflowActivityContext,inp):
    run,week,actor,kind=(inp[k] for k in ("run","week","actor","kind"))
    ps.attempt(run,week,actor,kind,"started")
    old=ps.existing(run,week,actor,kind)
    if old:
        pg.project(old);ps.attempt(run,week,actor,kind,"reconciled")
        return old["effects"]
    snapshot=ps.get_run(run)
    decision=pa.choose(run,week,actor,kind,snapshot)
    row,duplicate=ps.commit(run,week,actor,kind,decision,snapshot["revision"])
    # Persistent fault arming: on restart the existing txn check bypasses this branch.
    if not duplicate and kind=="strategy" and week==1 and snapshot["config"]["recovery_test"]:
        if os.getenv("RIPPLE_PRICING_FAULT_INJECTION")=="1":
            os._exit(71)  # AFTER atomic price commit, BEFORE graph sync or activity acknowledgement
    pg.project(row);ps.attempt(run,week,actor,kind,"reconciled" if duplicate else "completed")
    return row["effects"]

def pricing_final_activity(ctx:WorkflowActivityContext,inp):
    e=ps.evidence(inp["run"])
    if not e or not e["reconciliation"]["ok"] or e["document"]["stage"]!="complete":
        raise RuntimeError("pricing ledger did not reconcile")
    return {"id":e["id"],"weeks":len(e["document"]["weeks"]),"closed":e["document"]["economy"]["closed"],"reconciliation":e["reconciliation"]}

def ripple_pricing_v2_workflow(ctx:DaprWorkflowContext,inp):
    run=ctx.instance_id
    ids=yield ctx.call_activity(pricing_seed_activity,retry_policy=RETRY,input={"run":run,"config":inp["config"]})
    for week in range(1,7):
        for actor in ids["customers"]:
            yield ctx.call_activity(pricing_transaction_activity,retry_policy=RETRY,input={"run":run,"week":week,"actor":actor,"kind":"purchase"})
        for actor in ids["employees"]:
            yield ctx.call_activity(pricing_transaction_activity,retry_policy=RETRY,input={"run":run,"week":week,"actor":actor,"kind":"budget"})
        outcome=yield ctx.call_activity(pricing_transaction_activity,retry_policy=RETRY,input={"run":run,"week":week,"actor":"fogline","kind":"settlement"})
        if outcome["settlement"]["closed"] or week==6:break
        yield ctx.call_activity(pricing_transaction_activity,retry_policy=RETRY,input={"run":run,"week":week,"actor":"fogline","kind":"strategy"})
    return (yield ctx.call_activity(pricing_final_activity,retry_policy=RETRY,input={"run":run}))
