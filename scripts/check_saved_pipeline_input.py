"""Run no models: show that the saved failed extraction is blocked downstream."""
import json,pathlib,sys
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.retrieval_pipeline import retrieve_and_answer,UnreviewedGraph
data=json.loads((P/"runs/native_upstream_3b/extraction.json").read_text(encoding="utf-8"))
calls=[]
def forbidden(*args):
 calls.append("unexpected")
 raise RuntimeError("Model calls are forbidden in this offline check")
try:
 retrieve_and_answer("offline gate check",tree=None,
   graphs={"saved_real_output":{"review_status":data["status"]}},
   query_tags=forbidden,embed=forbidden,answer=forbidden,refine=forbidden,
   neighbour_mode="hops",neighbour_limit=16,directed=False)
 raise RuntimeError("Invalid graph was accepted")
except UnreviewedGraph as exc:
 report={"input":"runs/native_upstream_3b/extraction.json","input_status":data["status"],
   "status":"blocked_before_model_calls","reason":str(exc),"external_calls":len(calls),
   "scope":"Actual saved failure gate check, not end-to-end reproduction",
   "graph_written":False,"question_answered":False}
out=P/"runs/offline_pipeline";out.mkdir(exist_ok=True)
(out/"real_input_gate.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report))
