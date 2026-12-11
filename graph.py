"""Relate by Neo4j: the society's relationship graph, queried with Cypher to
decide who a consequence reaches. Connections are opened per call (Relate
connections are thread-affine and Dapr runs activities on worker threads).
"""
import logging
import os
import threading

import relate

_PATH = os.environ.get("RELATE_PATH", "./ripple-graph")
_lock = threading.Lock()
log = logging.getLogger("ripple.graph")


def q(cypher, params=None, strict=False):
    with _lock:
        try:
            c = relate.connect(_PATH)
            try:
                out = [dict(r) for r in c.execute(cypher, params or {})]
                c.commit()
                return out
            finally:
                c.close()
        except Exception as e:  # noqa: BLE001
            if strict:
                raise
            log.warning(f"Relate query failed: {e}")
            return []


def seed(sim, citizens, business, policy):
    q("MERGE (p:Policy {id:$id}) SET p.text=$t, p.version=$v",
      {"id": f"{sim}:policy:{policy['version']}", "t": policy["summary"], "v": policy["version"]})
    q("MERGE (s:TransportationService {id:'muni'}) SET s.name='Muni'")
    q("MATCH (p:Policy {id:$pid}), (s:TransportationService {id:'muni'}) MERGE (p)-[:CHANGES]->(s)",
      {"pid": f"{sim}:policy:{policy['version']}"})
    q("MERGE (b:Business {id:$id}) SET b.name=$n", {"id": f"{sim}:{business['id']}", "n": business["name"]})
    for p in citizens:
        cid = f"{sim}:{p['id']}"
        q("MERGE (c:Citizen {id:$id}) SET c.key=$k, c.name=$n, c.occupation=$o",
          {"id": cid, "k": p["id"], "n": p["name"], "o": p["occupation"]})
        q("MATCH (c:Citizen {id:$id}), (s:TransportationService {id:'muni'}) "
          "MERGE (c)-[:USES {weekly_trips:$t}]->(s)", {"id": cid, "t": p["weekly_muni_trips"]})
        if p["employer"] == business["id"]:
            q("MATCH (c:Citizen {id:$id}), (b:Business {id:$b}) MERGE (c)-[:WORKS_FOR]->(b)",
              {"id": cid, "b": f"{sim}:{business['id']}"})
        if p["weekly_cafe_spend"] > 0:
            q("MATCH (c:Citizen {id:$id}), (b:Business {id:$b}) MERGE (c)-[:SPENDS_AT]->(b)",
              {"id": cid, "b": f"{sim}:{business['id']}"})
    # Coworkers know each other
    q("MATCH (a:Citizen)-[:WORKS_FOR]->(b:Business {id:$b})<-[:WORKS_FOR]-(c:Citizen) "
      "WHERE a.id < c.id MERGE (a)-[:KNOWS]->(c)", {"b": f"{sim}:{business['id']}"})


def employees_of(sim, bid):
    return [r["key"] for r in q(
        "MATCH (c:Citizen)-[:WORKS_FOR]->(b:Business {id:$b}) RETURN c.key AS key",
        {"b": f"{sim}:{bid}"}, strict=True)]


def customers_of(sim, bid):
    return [r["key"] for r in q(
        "MATCH (c:Citizen)-[:SPENDS_AT]->(b:Business {id:$b}) RETURN c.key AS key",
        {"b": f"{sim}:{bid}"}, strict=True)]


def connections(sim, cid):
    return q("MATCH (c:Citizen {id:$id})-[r]-(x) RETURN type(r) AS rel, "
             "coalesce(x.name, x.text, x.id) AS other", {"id": f"{sim}:{cid}"})


def record_decision(sim, period, actor_label, actor_id, txn_id, action, status):
    q("MERGE (d:Decision {id:$t}) SET d.action=$a, d.period=$p, d.status=$s",
      {"t": txn_id, "a": action, "p": period, "s": status})
    q(f"MATCH (x:{actor_label} {{id:$x}}), (d:Decision {{id:$t}}) MERGE (x)-[:MADE_DECISION]->(d)",
      {"x": f"{sim}:{actor_id}", "t": txn_id})
    q("MERGE (p:Period {id:$pid}) SET p.n=$n WITH p MATCH (d:Decision {id:$t}) MERGE (d)-[:IN_PERIOD]->(p)",
      {"pid": f"{sim}:p{period}", "n": period, "t": txn_id})


def record_impact(sim, txn_id, target_label, target_id, kind, amount):
    iid = f"{txn_id}:impact:{target_id}"
    q("MERGE (i:Impact {id:$i}) SET i.kind=$k, i.amount=$a", {"i": iid, "k": kind, "a": amount})
    q("MATCH (d:Decision {id:$t}), (i:Impact {id:$i}) MERGE (d)-[:RESULTED_IN]->(i)", {"t": txn_id, "i": iid})
    q(f"MATCH (i:Impact {{id:$i}}), (x:{target_label} {{id:$x}}) MERGE (i)-[:AFFECTED]->(x)",
      {"i": iid, "x": f"{sim}:{target_id}"})


def record_memory(sim, cid, txn_id, text):
    eid = f"{txn_id}:event:{cid}"
    q("MERGE (e:Event {id:$e}) SET e.text=$t", {"e": eid, "t": text})
    q("MATCH (c:Citizen {id:$c}), (e:Event {id:$e}) MERGE (c)-[:REMEMBERS]->(e)",
      {"c": f"{sim}:{cid}", "e": eid})


def causal_chains(sim):
    """Decision -> Impact -> affected node -> that node's later decisions."""
    return q("MATCH (a)-[:MADE_DECISION]->(d:Decision)-[:RESULTED_IN]->(i:Impact)-[:AFFECTED]->(x) "
             "WHERE a.id STARTS WITH $s "
             "OPTIONAL MATCH (x)-[:MADE_DECISION]->(d2:Decision) WHERE d2.period > d.period "
             "RETURN a.name AS actor, d.action AS decision, d.period AS period, i.kind AS impact, "
             "i.amount AS amount, x.name AS affected, collect(d2.action) AS later_decisions",
             {"s": sim})


def edges(sim):
    return q("MATCH (a)-[r]->(b) WHERE a.id STARTS WITH $s AND "
             "(a:Citizen OR a:Business OR a:Policy) AND "
             "(b:Citizen OR b:Business OR b:TransportationService) "
             "RETURN coalesce(a.name,a.id) AS source, type(r) AS rel, coalesce(b.name,b.id) AS target",
             {"s": sim})
