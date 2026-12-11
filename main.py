"""RIPPLE API + UI. Startup pattern from diagridio/catalyst-quickstarts workflow/python/main.py."""
import json
import logging
import os
from pathlib import Path

import uvicorn
from dapr.ext.workflow import DaprWorkflowClient, WorkflowRuntime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import graph
import worldview
from workflow import (analyst_activity, policy_activity, arm_crash, business_respond_activity,
                      citizen_decide_activity, ripple_workflow, seed_activity, ROOT)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ripple")

runtime = WorkflowRuntime()
runtime.register_workflow(ripple_workflow)
for a in (seed_activity, citizen_decide_activity, business_respond_activity, policy_activity, analyst_activity):
    runtime.register_activity(a)
runtime.start()
client = DaprWorkflowClient()
app = FastAPI(title="RIPPLE")

# Fault injection exists ONLY when this is set (ripple.yaml sets it for local dev).
FAULTS = os.environ.get("RIPPLE_ENABLE_FAULT_INJECTION") == "1"

POLICY = {
    "version": "sfmta-2027-01",
    "summary": "SFMTA adult single-ride Muni fare (Clipper) rises from $2.85 to $3.00, "
               "approved in the SFMTA 2026-28 budget, effective Jan 4, 2027.",
    "fare_old": 2.85, "fare_new": 3.00,
}


SCENARIOS = {   # hypothetical layers on top of the approved fare change; all from policies.py
    "fare-only": [],
    "fare+wage21": [{"period": 2, "policy_id": "sf-minimum-wage", "parameters": {"hourly_wage": 21.0}}],
    "fare+wage21+subsidy": [
        {"period": 2, "policy_id": "sf-minimum-wage", "parameters": {"hourly_wage": 21.0}},
        {"period": 3, "policy_id": "transit-subsidy",
         "parameters": {"subsidy_weekly": 10.0, "income_threshold_weekly": 800.0}}],
}


class Start(BaseModel):
    id: str
    crash_citizen: str | None = None   # e.g. "priya": crash after her period-1 commit
    scenario: str = "fare+wage21+subsidy"
    lab: str | dict | None = None       # Policy Lab preset name or custom levers (see lab.py)
    branch_of: str | None = None        # an approved intervention runs as a new branch of this sim


@app.get("/ripple/scenarios")
def scenarios():
    return SCENARIOS


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/ripple/start")
def start(req: Start):
    if client.get_workflow_state(req.id) is not None:
        return {"id": req.id, "started": False, "note": "instance exists; not starting a second one"}
    if req.lab is None and req.scenario not in SCENARIOS:
        raise HTTPException(400, f"unknown scenario; choose one of {list(SCENARIOS)}")
    if req.crash_citizen and not FAULTS:
        raise HTTPException(403, "fault injection disabled")
    if req.lab is not None:
        import lab
        try:
            policy, scenario = lab.build(req.lab)
        except ValueError as e:
            raise HTTPException(400, str(e))
    else:
        policy, scenario = POLICY, SCENARIOS[req.scenario]
    if req.branch_of:
        policy = {**policy, "branch_of": req.branch_of}
    client.schedule_new_workflow(workflow=ripple_workflow, input={"policy": policy, "scenario": scenario},
                                 instance_id=req.id)
    arm_crash(1, req.crash_citizen)
    log.info(f">>> START simulation {req.id} (crash armed for: {req.crash_citizen})")
    return {"id": req.id, "started": True}


@app.get("/ripple/status/{sim}")
def status(sim: str):
    s = client.get_workflow_state(sim)
    if s is None:
        return {"id": sim, "exists": False}
    return {"id": sim, "status": s.runtime_status.name, "updated": str(s.last_updated_at),
            "output": json.loads(s.serialized_output) if s.serialized_output else None}


@app.get("/ripple/world/{sim}")
def world(sim: str):
    """Everything the UI shows, read from persisted state (SQLite + Relate)."""
    st = client.get_workflow_state(sim)
    running = bool(st) and st.runtime_status.name == "RUNNING"
    return worldview.build(sim, graph, running)


@app.post("/crash/kill")
async def crash_kill():
    if not FAULTS:
        raise HTTPException(404)
    log.warning(">>> /crash/kill: killing worker")
    os._exit(1)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5002)
