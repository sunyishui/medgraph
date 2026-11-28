import json,pathlib
from neo4j import GraphDatabase
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/multidoc_mesh"
g=json.loads((O/"view_graph.json").read_text(encoding="utf-8"));cfg=json.loads((P/".local_config.json").read_text(encoding="utf-8"))
driver=GraphDatabase.driver(cfg["neo4j_uri"],auth=(cfg["neo4j_user"],cfg["neo4j_password"]));driver.verify_connectivity();run="multidoc_mesh_v1"
def clean(d):return {k:(json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v) for k,v in d.items() if v is not None and k!="embedding"}
with driver.session() as s:
 for n in g["nodes"]:
  s.run("MERGE (n:MedGraphEntity {run_id:$run,id:$id}) SET n += $props",run=run,id=n["id"],props={**clean(n),"review_status":"unreviewed"}).consume()
 for e in g["edges"]:
  kind=e.get("type","RELATED_TO")
  if kind not in {"REFERENCE","DEFINITION","HAS_BROADER_TERM","RELATED_TO"}:kind="RELATED_TO"
  s.run("MATCH (a:MedGraphEntity {run_id:$run,id:$src}),(b:MedGraphEntity {run_id:$run,id:$tgt}) MERGE (a)-[r:"+kind+" {run_id:$run,id:$id}]->(b) SET r += $props",
     run=run,src=e["source"],tgt=e["target"],id=e["id"],props=clean(e)).consume()
 counts=s.run("MATCH (n:MedGraphEntity {run_id:$run}) RETURN n.layer AS layer,count(n) AS count",run=run).data()
 edges=s.run("MATCH (:MedGraphEntity {run_id:$run})-[r {run_id:$run}]->() RETURN type(r) AS type,count(r) AS count",run=run).data()
driver.close()
if sum(x["count"] for x in counts)!=len(g["nodes"]) or sum(x["count"] for x in edges)!=len(g["edges"]):raise RuntimeError("Readback mismatch")
report={"status":"persisted_and_read_back","run_id":run,"node_counts":counts,"edge_counts":edges,"semantic_accuracy_verified":False,"browser":"http://127.0.0.1:7475"}
(O/"neo4j_readback.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(report,ensure_ascii=False),flush=True)
