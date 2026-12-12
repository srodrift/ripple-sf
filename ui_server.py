"""RIPPLE UI server: a separate process from the simulation worker.

  uv run uvicorn ui_server:app --port 3000 --reload

It serves the frontend and /api/*. It reads persisted state (SQLite) directly,
so the city stays visible while the worker is offline. Anything that needs the
worker (workflow status, the Relate graph) is proxied when the worker is up and
served from the last cached copy when it isn't, clearly flagged as cached.
"""
import json
import os
import time
from uuid import uuid4
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import state
import worldview

ROOT = Path(__file__).parent
WORKER = os.environ.get("RIPPLE_WORKER_URL", "http://localhost:5002")
DEV = os.environ.get("RIPPLE_UI_DEV", "1") == "1"   # local dev only: allows /api/crash
app = FastAPI(title="RIPPLE UI")
_cache = {}   # sim -> {"graph", "chains", "connections", "status", "at"}


def worker_get(path, timeout=1.5):
    try:
        r = requests.get(WORKER + path, timeout=timeout)
        return r.json() if r.ok else None
    except requests.RequestException:
        return None


@app.get("/")
def index():
    """The game view when it exists; the classic view stays available at /classic as a fallback."""
    game = ROOT / "static" / "game.html"
    page = game if game.exists() else ROOT / "static" / "index.html"
    return FileResponse(page, headers={"Cache-Control": "no-store"})


@app.get("/classic")
def classic():
    return FileResponse(ROOT / "static" / "classic.html", headers={"Cache-Control": "no-store"})


@app.get("/api/worker")
def worker():
    health = worker_get("/health", 1.0)
    return {"online": isinstance(health, dict) and health.get("ok") is True, "url": WORKER}


@app.get("/api/world/{sim}")
def world(sim: str):
    live = worker_get(f"/ripple/world/{sim}", 4.0)
    status = worker_get(f"/ripple/status/{sim}")
    if live and live.get("exists"):
        _cache[sim] = {"graph": live["graph"], "chains": live["chains"],
                       "connections": {c["id"]: c["connections"] for c in live["citizens"]},
                       "status": (status or {}).get("status"), "at": time.time()}
        st = (status or {}).get("status")
        live.update(worker_online=True, workflow_status=st, graph_cached=False,
                    simulation_phase={"COMPLETED": "completed", "RUNNING": "running", "FAILED": "failed"}.get(st, "starting"),
                    recovered=any(a["outcome"] == "reconciled" for a in live["attempts"]))
        return live
    online = worker()["online"]
    w = worldview.build(sim, None, running=False)
    if not w.get("exists"):
        return {**w, "worker_online": online}
    c = _cache.get(sim, {})
    for cit in w["citizens"]:
        cit["connections"] = c.get("connections", {}).get(cit["id"], [])
    # Distinguish a finished simulation from an interrupted one while the worker is down:
    # the analyst's report event is written only by the workflow's final activity.
    done = any(e["kind"] == "report" for e in w["events"])
    derived = "COMPLETED (from ledger)" if done else ("INTERRUPTED (worker offline)" if not online else "STARTING")
    w.update(graph=c.get("graph", []), chains=c.get("chains", []), worker_online=online,
             simulation_phase="completed" if done else ("interrupted" if not online else "starting"),
             workflow_status=(status or {}).get("status") or (f"{c['status']} (last seen)" if c.get("status") else derived),
             graph_cached=bool(c), graph_cached_at=c.get("at"),
             recovered=any(a["outcome"] == "reconciled" for a in w["attempts"]))
    return w


@app.get("/api/status/{sim}")
def status(sim: str):
    return worker_get(f"/ripple/status/{sim}") or {"id": sim, "worker_online": False}


@app.get("/api/scenarios")
def scenarios():
    return worker_get("/ripple/scenarios") or {"note": "worker offline"}


# Independent v2 worker. These endpoints never write to the v1 simulation API.
PRICING_WORKER = os.environ.get("RIPPLE_PRICING_WORKER_URL", "http://127.0.0.1:5003")

def pricing_get(path, timeout=2):
    try:
        r=requests.get(PRICING_WORKER+path,timeout=timeout)
        return r.json() if r.ok else None
    except (requests.RequestException, ValueError):
        return None

@app.get("/api/pricing/worker")
def pricing_worker():
    health=pricing_get("/health") or {}
    online=health.get("ok") is True and health.get("mode")=="pricing-v2"
    return dict(online=online,model_configured=online and health.get("model_configured") is True)

class PricingStart(BaseModel):
    id: str
    config: dict

@app.post("/api/pricing/start")
def pricing_start(req: PricingStart):
    import pricing_state as ps
    try:
        ps.validate_id(req.id)
        cfg=ps.normalize(req.config)
    except ValueError as e:
        raise HTTPException(400,str(e))
    if cfg["recovery_test"]:
        raise HTTPException(403,"use explicit local recovery proof instructions")
    if not pricing_worker()["model_configured"]:
        raise HTTPException(503,"pricing worker or model configuration unavailable")
    try:
        r=requests.post(PRICING_WORKER+"/pricing/start",json={"id":req.id,"config":cfg},timeout=10)
        return JSONResponse(r.json(),status_code=r.status_code)
    except (requests.RequestException,ValueError):
        raise HTTPException(503,"start unconfirmed; inspect requested run ID before retrying")

@app.get("/api/pricing/world/{run}")
def pricing_world(run: str):
    import pricing_state as ps
    import pricing_view
    try:ps.validate_id(run)
    except ValueError as e:raise HTTPException(400,str(e))
    online=pricing_worker()["online"]
    status=(pricing_get("/pricing/status/"+run) or {}).get("status") if online else None
    graph=pricing_get("/pricing/graph/"+run) if online and ps.get_run(run) else None
    return pricing_view.build(run,online,status,graph.get("edges") if graph else None)

@app.get("/api/pricing/export/{run}")
def pricing_export(run: str):
    import pricing_state as ps
    try:ps.validate_id(run)
    except ValueError as e:raise HTTPException(400,str(e))
    data=pricing_get("/pricing/export/"+run,5)
    if not data:raise HTTPException(409,"authenticated completed pricing run required")
    return JSONResponse(data,headers={"Content-Disposition":f'attachment; filename="{run}.json"'})

@app.get("/api/pricing/evaluate")
def pricing_evaluation(fare: int = 500, wage: int = 2500, increase: int = 5,
                       discount: int = 15, target: str = "leo", cash: int = 300000,
                       profiles: str = "{}"):
    """Read-only six-week controlled evaluation; also available in recorded mode."""
    from pricing_api import compare
    if len(profiles) > 4096:
        raise HTTPException(400, "profile input too large")
    try:
        return compare(fare, wage, increase, discount, target, cash, json.loads(profiles))
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/lab/options")
def lab_options():
    import lab
    return lab.options()


@app.get("/api/monitor/{sim}")
def monitor_eval(sim: str):
    import monitor
    return monitor.evaluate(sim)


@app.post("/api/monitor/{sim}/recommend")
def monitor_recommend(sim: str):
    """Alerts -> Policymaker agent -> a PROPOSED corrective scenario. Never applied without approval."""
    import monitor
    return monitor.recommend(sim)


@app.get("/api/recorded")
def recorded_list():
    """Completed runs that have a saved world snapshot in evidence/ (read-only)."""
    ev = ROOT / "evidence"
    return sorted(d.name for d in ev.iterdir() if (d / "03-world.json").exists()) if ev.exists() else []


@app.get("/api/recorded/{sim}")
def recorded(sim: str):
    """Recorded evidence for one run: world snapshot, final status, and the FIRST
    proof-script block of summary.txt (later blocks are repeat invocations)."""
    if sim not in recorded_list():
        raise HTTPException(404, "no recorded evidence for that id")
    d = ROOT / "evidence" / sim
    lines, block = [], []
    for ln in (d / "summary.txt").read_text().splitlines():
        block.append(ln)
        if "Evidence saved to" in ln:
            lines = block; break
    return {"sim": sim, "world": json.loads((d / "03-world.json").read_text()),
            "final_status": json.loads((d / "02-final-status.json").read_text()),
            "summary_lines": lines or block, "recorded": True}


@app.get("/records")
def records_page():
    return FileResponse(ROOT / "static" / "records.html", headers={"Cache-Control": "no-store"})


@app.get("/api/devstatus")
def devstatus():
    return json.loads((ROOT / "DEVSTATUS.json").read_text())


@app.get("/api/policies")
def policies():
    try:
        import policies as p
        return p.POLICIES if hasattr(p, "POLICIES") else p.library()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"policy library pending integration: {e}")


class Start(BaseModel):
    id: str
    crash_citizen: str | None = None
    scenario: str = "fare+wage21+subsidy"
    lab: str | dict | None = None
    branch_of: str | None = None


@app.post("/api/start")
def start(req: Start):
    if req.id in recorded_list():
        raise HTTPException(409, "Recorded experiment ID is reserved. Choose a new ID.")
    try:
        r = requests.post(WORKER + "/ripple/start", json=req.model_dump(), timeout=10)
        return JSONResponse(r.json(), status_code=r.status_code)
    except requests.RequestException:
        raise HTTPException(503, "worker offline")


@app.post("/api/crash")
def crash():
    if not DEV:
        raise HTTPException(404)
    try:
        requests.post(WORKER + "/crash/kill", timeout=3)
    except requests.RequestException:
        pass  # a reset connection is the expected answer from a killed process
    time.sleep(0.5)
    return {"worker_online": worker_get("/health", 1.0) is not None,
            "note": "Kill requested. Restart the worker with the same diagrid dev run command."}


class Propose(BaseModel):
    text: str


@app.post("/api/policy/propose")
def propose(req: Propose):
    try:
        import policymaker
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"policymaker pending integration: {e}")
    return {"proposal": policymaker.propose(req.text)}


class Approve(BaseModel):
    sim: str
    proposal: dict
    approved: bool = True
    start_branch: bool = False
    branch_id: str | None = None
    edits: dict | None = None      # human modifications to the proposal's parameters


@app.post("/api/policy/approve")
def approve(req: Approve):
    """Records the human decision. It never mutates an existing simulation; an approved
    intervention runs as a NEW branch (branch_of=sim) so history is never rewritten."""
    proposal = {**req.proposal, "parameters": {**(req.proposal.get("parameters") or {}), **(req.edits or {})}}
    with state.db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY AUTOINCREMENT, sim TEXT, "
                  "proposal TEXT, approved INTEGER, at REAL)")
        c.execute("INSERT INTO approvals(sim,proposal,approved,at) VALUES (?,?,?,?)",
                  (req.sim, json.dumps(proposal), int(req.approved), time.time()))
    out = {"recorded": True, "approved": req.approved,
           "note": "Applies to a new simulation branch; history of existing runs is never rewritten."}
    if req.approved and req.start_branch:
        import lab
        parent = state.policy(req.sim) or {}
        scen = []
        for t in state.rows("SELECT decision FROM ledger WHERE sim=? AND kind='policy'", (req.sim,)):
            d = json.loads(t["decision"]); scen.append({"policy_id": d["policy_id"], "parameters": d["parameters"]})
        try:
            spec = lab.from_proposal(parent, proposal, scen)
        except ValueError as e:
            raise HTTPException(400, str(e))
        bid = req.branch_id or f"ripple-branch-{uuid4().hex}"
        if bid in recorded_list():
            raise HTTPException(409, "Recorded experiment ID is reserved.")
        try:
            r = requests.post(WORKER + "/ripple/start", json={"id": bid, "lab": spec, "branch_of": req.sim}, timeout=10)
            reply = r.json()
            started = r.ok and reply.get("id") == bid and reply.get("started") is True
            out.update(branch_id=bid, branch_spec=spec, branch_started=started, worker_response=reply)
        except requests.RequestException:
            out.update(branch_id=bid, branch_spec=spec, branch_started=False, note2="worker offline")
    return out


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


# Compatibility aliases so the v1 page keeps working until the new frontend lands.
@app.get("/health")
def health_alias():
    if worker_get("/health", 1.0) is None:
        raise HTTPException(503, "worker offline")
    return {"ok": True}


app.add_api_route("/ripple/world/{sim}", world, methods=["GET"])
app.add_api_route("/ripple/status/{sim}", status, methods=["GET"])
app.add_api_route("/ripple/start", start, methods=["POST"])
