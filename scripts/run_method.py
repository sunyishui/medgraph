"""Preflight or execute the connected method with real local dependencies."""
import argparse,json,pathlib,sys,traceback
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--manifest",type=pathlib.Path,required=True)
 ap.add_argument("--output",type=pathlib.Path,required=True)
 ap.add_argument("--execute",action="store_true")
 ap.add_argument("--allow-unreviewed",action="store_true")
 a=ap.parse_args()
 if a.output.exists():raise ValueError("Choose a new output directory")
 a.output.mkdir(parents=True)
 def save(name,obj):(a.output/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
 manifest=json.loads(a.manifest.read_text(encoding="utf-8"))
 missing=[];paths={}
 for key in ["top_documents","middle_documents","bottom_graphs"]:
  value=manifest.get(key)
  if not isinstance(value,str) or not value:missing.append({"input":key,"reason":"path not configured"});continue
  path=pathlib.Path(value)
  if not path.is_absolute():path=P/path
  paths[key]=path
  if not path.is_file():missing.append({"input":key,"path":str(path),"reason":"file absent"})
 report={"status":"blocked_missing_inputs" if missing else "inputs_present","missing_inputs":missing,
  "model_calls":0,"execute_requested":a.execute,"full_method_run_completed":False,
  "manifest":manifest,"scope":"Preflight only until execute is requested"}
 save("status.json",report)
 if missing or not a.execute:
  print(json.dumps(report,ensure_ascii=False),flush=True);return
 events=[];calls=[]
 def emit(stage,value):
  events.append({"stage":stage,"data":value})
  save("events.json",events)
  if stage=="model_call":
   calls.append(value);save("model_calls.json",calls)
  print("stage:",stage,flush=True)
 try:
  loaded={k:json.loads(v.read_text(encoding="utf-8")) for k,v in paths.items()}
  for key in ["top_documents","middle_documents"]:
   if isinstance(loaded[key],dict):loaded[key]=[loaded[key]]
   if not isinstance(loaded[key],list):raise ValueError("Expected document array: "+key)
  bottom=loaded["bottom_graphs"]
  if isinstance(bottom,dict):bottom=bottom["subgraphs"]
  if not isinstance(bottom,list):raise ValueError("Expected prepared bottom subgraph array")
  from repro.local_backend import LocalBackend
  from repro.method_pipeline import run_method
  backend=LocalBackend(P,emit)
  result=run_method(top_documents=loaded["top_documents"],middle_documents=loaded["middle_documents"],
    bottom_graphs=bottom,chunker=backend.chunker(),extract=backend.extract,embed=backend.embed,
    call_model=lambda s,u:backend.call(s,u,json_mode=True),token_count=backend.token_count,
    tag=backend.tag_graph,summarize_tags=backend.summarize_tags,query_tags=backend.tags,
    answer=backend.answer,refine=backend.refine,question=manifest["question"],emit=emit,
    allow_unreviewed=a.allow_unreviewed,embedding_model="BAAI/bge-small-en-v1.5",
    threshold=manifest.get("threshold",.6),neighbour_mode=manifest["neighbour_mode"],
    neighbour_limit=manifest.get("neighbour_limit",16),directed=manifest.get("directed",False))
  save("result.json",result)
  (a.output/"answer.txt").write_text(result["result"]["response"],encoding="utf-8")
  report.update(status=result["status"],model_calls=len(calls),full_method_run_completed=True,
    semantic_accuracy_verified=False,scope="Connected supplementary chain, in-memory graph, not original performance")
  save("status.json",report)
 except Exception as exc:
  report.update(status="failed",error=type(exc).__name__+": "+str(exc),model_calls=len(calls))
  save("status.json",report)
  (a.output/"traceback.txt").write_text(traceback.format_exc(),encoding="utf-8")
  raise
if __name__=="__main__":main()
