"""Relate projection of committed pricing transactions. SQLite is authoritative."""
import graph

def q(query,params):
    return graph.q(query,params,strict=True)

def seed(run,cids,employees):
    q("MERGE (b:Business {id:$id}) SET b.name='Fogline Café'",{"id":run+":fogline"})
    for cid in [*cids,*employees]:
        q("MERGE (c:Citizen {id:$id}) SET c.key=$key, c.name=$name",{"id":run+":"+cid,"key":cid,"name":cid})
        rel="SPENDS_AT" if cid in cids else "WORKS_FOR"
        q("MATCH (c:Citizen {id:$c}), (b:Business {id:$b}) MERGE (c)-[:"+rel+"]->(b)",{"c":run+":"+cid,"b":run+":fogline"})

def participants(run):
    return sorted(graph.customers_of(run,"fogline")), sorted(graph.employees_of(run,"fogline"))

def connections(run,actor):
    return q("MATCH (c:Citizen {id:$id})-[r]-(x) RETURN type(r) AS rel, coalesce(x.name,x.id) AS other",{"id":run+":"+actor})

def project(t):
    run=t["run"];actor=t["actor"];tid=t["txn_id"]
    q("MERGE (d:Decision {id:$id}) SET d.action=$action, d.period=$period, d.status='applied'",
      {"id":tid,"action":t["decision"].get("action",t["kind"]),"period":t["period"]})
    label="Business" if actor=="fogline" else "Citizen"
    q("MATCH (a:"+label+" {id:$a}), (d:Decision {id:$d}) MERGE (a)-[:MADE_DECISION]->(d)",{"a":run+":"+actor,"d":tid})
    if t["kind"]=="purchase":
        row=t["effects"]["purchase"]
        q("MERGE (p:PurchaseDecision {id:$id}) SET p.units=$units,p.price_cents=$price,p.week=$week",
          {"id":tid+":purchase","units":row["units"],"price":row["price"],"week":t["period"]})
        q("MATCH (d:Decision {id:$d}),(p:PurchaseDecision {id:$p}),(b:Business {id:$b}) MERGE (d)-[:RESULTED_IN]->(p) MERGE (p)-[:AT]->(b)",
          {"d":tid,"p":tid+":purchase","b":run+":fogline"})
    if t["kind"]=="strategy":
        for cid in ("maya","tomas"):
            before=t["effects"]["hours_before"][cid];after=t["effects"]["hours_after"][cid]
            if before!=after:
                q("MATCH (d:Decision {id:$d}),(c:Citizen {id:$c}) MERGE (d)-[:AFFECTED]->(c)",{"d":tid,"c":run+":"+cid})

def edges(run):
    return q("MATCH (a:Citizen)-[r]->(b:Business) WHERE a.id STARTS WITH $prefix RETURN a.key AS source, type(r) AS rel, b.name AS target",{"prefix":run+":"})
