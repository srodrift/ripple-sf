"""Dedicated v2 worker. Original appID, port, DB and workflow histories stay untouched."""
import os
from pathlib import Path
os.environ.setdefault("RELATE_PATH",str(Path(__file__).resolve().with_name("ripple-pricing-graph")))
from dapr.ext.workflow import DaprWorkflowClient,WorkflowRuntime
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel
import pricing_state as ps
import pricing_graph as pg
import pricing_workflow as pw

runtime=WorkflowRuntime()
runtime.register_workflow(pw.ripple_pricing_v2_workflow)
for activity in (pw.pricing_seed_activity,pw.pricing_transaction_activity,pw.pricing_final_activity):
    runtime.register_activity(activity)
runtime.start()
client=DaprWorkflowClient()
app=FastAPI(title="RIPPLE 2.0 pricing worker")

class Start(BaseModel):
    id:str
    config:dict

@app.get("/health")
def health():
    return {"ok":True,"mode":"pricing-v2","model_configured":bool(os.getenv("OPENAI_API_KEY")) and os.getenv("RIPPLE_TEST_MODE")!="1",
            "fault_injection":os.getenv("RIPPLE_PRICING_FAULT_INJECTION")=="1"}

@app.post("/pricing/start")
def start(req:Start):
    try:ps.validate_id(req.id);cfg=ps.normalize(req.config)
    except ValueError as e:raise HTTPException(400,str(e))
    if not health()["model_configured"]:raise HTTPException(503,"real CrewAI configuration required; test mode disabled")
    if cfg["recovery_test"] and not health()["fault_injection"]:raise HTTPException(403,"fault injection disabled")
    if ps.get_run(req.id) or client.get_workflow_state(req.id) is not None:raise HTTPException(409,"run ID already exists")
    client.schedule_new_workflow(workflow=pw.ripple_pricing_v2_workflow,input={"config":cfg},instance_id=req.id)
    return {"id":req.id,"started":True,"mode":"autonomous","recovery_test":cfg["recovery_test"]}

@app.get("/pricing/status/{run}")
def status(run:str):
    try:ps.validate_id(run)
    except ValueError as e:raise HTTPException(400,str(e))
    st=client.get_workflow_state(run)
    return {"id":run,"status":st.runtime_status.name if st else None}

@app.get("/pricing/graph/{run}")
def relationship_graph(run:str):
    ps.validate_id(run)
    return {"edges":pg.edges(run)}

@app.get("/pricing/export/{run}")
def export(run:str):
    st=status(run)
    e=ps.evidence(run)
    if not e or st["status"]!="COMPLETED" or not e["reconciliation"]["ok"] or e["document"]["stage"]!="complete":
        raise HTTPException(409,"completed and reconciled Diagrid run required")
    return dict(e,workflow_status="COMPLETED",graph=pg.edges(run))
