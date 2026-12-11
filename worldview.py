"""Builds the world snapshot from persisted state. Used by the worker (with the
Relate graph) and by the UI server (SQLite only, with the last cached graph)."""
import json
from pathlib import Path

import metrics
import state

ROOT = Path(__file__).parent
KEEP = {"USES", "WORKS_FOR", "SPENDS_AT", "KNOWS"}


def activity(c, sim, running):
    att = state.rows("SELECT outcome FROM attempts WHERE sim=? AND actor=? ORDER BY id DESC LIMIT 1", (sim, c["id"]))
    if running and att and att[0]["outcome"] == "started":
        return "responding"
    hit = state.one("SELECT kind FROM events WHERE sim=? AND kind='impact' AND text LIKE ? ORDER BY id DESC LIMIT 1",
                    (sim, f"%{c['name']}%hours%"))
    if hit:
        return "evaluating"
    if c["employer"] == "fogline":
        return "at_work"
    if c["cafe_spend"] > 0:
        return "cafe"
    return "commuting" if c["trips"] > 0 else "home"


def build(sim, graph_mod=None, running=False):
    if not state.policy(sim):
        return {"id": sim, "exists": False}
    cits = state.rows("SELECT * FROM citizens WHERE sim=?", (sim,))
    for c in cits:
        c["baseline"] = json.loads(c["baseline"]); c["options"] = json.loads(c["options"])
        c["neighborhood"] = c["baseline"].get("neighborhood")
        c["memories"] = state.memories(sim, c["id"])
        c["identity_md"] = (ROOT / "citizens" / f"{c['id']}.md").read_text().split("---", 2)[2].strip()
        c["decisions"] = [dict(t, decision=json.loads(t["decision"]), effects=json.loads(t["effects"]))
                          for t in state.rows("SELECT * FROM ledger WHERE sim=? AND actor=? ORDER BY created_at",
                                              (sim, c["id"]))]
        c["activity"] = activity(c, sim, running)
        c["connections"] = [x for x in graph_mod.connections(sim, c["id"]) if x["rel"] in KEEP] if graph_mod else []
    biz = state.business(sim)
    if biz:
        biz["neighborhood"] = json.loads(biz["baseline"]).get("neighborhood")
    w = {"id": sim, "exists": True, "policy": state.policy(sim), "citizens": cits, "business": biz,
         "events": state.rows("SELECT * FROM events WHERE sim=? ORDER BY id", (sim,)),
         "attempts": state.rows("SELECT * FROM attempts WHERE sim=? ORDER BY id", (sim,)),
         "ledger_count": state.one("SELECT count(*) n FROM ledger WHERE sim=?", (sim,))["n"],
         "metrics": metrics.report(sim),
         "graph": graph_mod.edges(sim) if graph_mod else [],
         "chains": graph_mod.causal_chains(sim) if graph_mod else []}
    try:
        import pulse
        w["pulse"] = pulse.pulse(sim)
    except Exception:  # noqa: BLE001  (module pending or failed: UI shows "pending integration")
        pass
    try:
        import policies
        w["policies"] = policies.POLICIES if hasattr(policies, "POLICIES") else policies.library()
    except Exception:  # noqa: BLE001
        pass
    return w
