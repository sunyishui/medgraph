"""Run actual 2+2 documents + public MeSH using free local model."""
import argparse,hashlib,json,pathlib,sys,traceback,time
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.bounded_local_backend import BoundedLocalBackend
from repro.grounded_local_backend import GroundedLocalBackend
from repro.mesh_graph import mesh_to_graph
from repro.method_pipeline import run_method
ap=argparse.ArgumentParser()
ap.add_argument("--repair",action="store_true",help="Original-source extraction, multiple routes and extractive evidence answers")
ap.add_argument("--stop-after",choices=["extraction","relations","assembly","tag_tree","answer"],help="Save the chosen stage and exit before starting the next one")
ap.add_argument("--route-count",type=int,default=2)
ap.add_argument("--tag-floor",type=float,default=.5)
args=ap.parse_args()
O=P/("runs/multidoc_mesh_repaired" if args.repair else "runs/multidoc_mesh");O.mkdir(parents=True,exist_ok=True)
events=[];seq=0;started=time.monotonic()
status={"status":"running","method":"MedGraphRAG small-scale adapted with MeSH","semantic_accuracy_verified":False,
 "source_scope":"2 user-corpus paper excerpts + 2 distinct reference paper excerpts + actual MeSH RDF",
 "adaptations":["MeSH instead of UMLS","Short excerpts not full papers","Bounded JSON output protocol; max5 extracted entities/max3 relations per chunk",
  "For MeSH bottom matching no UMLS type equality","Reconstructed semantic and relationship prompts","In-memory/JSON graph, no paper-scale benchmark"]}
status["repair_configuration"]={"enabled":args.repair,"route_count":args.route_count if args.repair else 1,
 "tag_floor":args.tag_floor if args.repair else None,
 "answer_mode":"extractive_original_source" if args.repair else "legacy_generative",
 "summary_only_refinement":not args.repair}
def save(n,x):(O/n).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding="utf-8")
def emit(stage,data):
 global seq
 seq+=1;events.append({"stage":stage,"data":data})
 save("events.json",events)
 save("status.json",{**status,"last_stage":stage,"events":seq,"seconds":time.monotonic()-started})
 print("STAGE",seq,stage,data.get("finish_reason",""),flush=True)
 if stage=="assembled_graphs":
  save("assembled_graphs.json",data)
  unique={};edges={};layers={}
  for g in data["graphs"].values():
   for n in g["nodes"]:unique[n["id"]]={k:v for k,v in n.items() if k not in {"embedding","raw_descriptor","raw_concept"}}
   for e in g["edges"]:
    key=json.dumps(e,sort_keys=True,ensure_ascii=False);edges[hashlib.sha256(key.encode()).hexdigest()[:16]]=e
  compact={"nodes":list(unique.values()),"edges":[{"id":k,**v} for k,v in edges.items()],
    "counts":data["counts"],"semantic_accuracy_verified":False}
  save("view_graph.json",compact)
 if stage=="tag_tree":save("tag_tree.json",data)
 if stage=="answer":save("answer_result.json",data)
 if stage=="grounded_answer_audit":save("grounded_answer_audit.json",data)
try:
 backend=(GroundedLocalBackend if args.repair else BoundedLocalBackend)(P,emit,O/"model_cache")
 records=json.loads((P/"data/multidoc_mesh/mesh_terms.json").read_text(encoding="utf-8"))
 bottom=mesh_to_graph(records,embed=backend.embed,embedding_model="BAAI/bge-small-en-v1.5")
 save("mesh_bottom_graph.json",bottom)
 status["bottom_nodes"]=len(bottom["nodes"]);status["bottom_edges"]=len(bottom["edges"])
 top=json.loads((P/"data/multidoc_mesh/top_documents.json").read_text(encoding="utf-8"))
 middle=json.loads((P/"data/multidoc_mesh/middle_documents.json").read_text(encoding="utf-8"))
 save("sources.json",{"top_documents":top,"middle_documents":middle,
     "mesh_descriptors":[{"id":r["id"],"uri":r["uri"],"name":r["name"]} for r in records]})
 result=run_method(top_documents=top,middle_documents=middle,bottom_graphs=[bottom],chunker=backend.chunker(),
   extract=backend.extract,embed=backend.embed,call_model=backend.relation_call,token_count=backend.token_count,
   tag=backend.tag_graph,summarize_tags=backend.summarize_tags,query_tags=backend.tags,answer=backend.answer,
   refine=backend.refine,question="According to these documents, what lifestyle interventions are discussed for hypertension and blood pressure? Distinguish studies and preserve source identifiers.",
   emit=emit,allow_unreviewed=True,embedding_model="BAAI/bge-small-en-v1.5",
   threshold=.6,neighbour_mode="hops",neighbour_limit=2,directed=False,
   extraction_input="source_paragraphs" if args.repair else "propositions",
   route_count=args.route_count if args.repair else 1,
   tag_min_similarity=args.tag_floor if args.repair else None,refine_answer=not args.repair,stop_after=args.stop_after)
 save("result.json",result)
 if result["status"]=="paused":
  status.update(status="paused_at_stage",stage=result["stage"],seconds=time.monotonic()-started,
   next_stage_requires_user=True)
 else:
  (O/"answer.txt").write_text(result["result"]["response"],encoding="utf-8")
  status.update(status="completed_actual_multidoc_run",graph_counts=result["graph_counts"],
   refinement_steps=len(result["result"]["refinement_steps"]),seconds=time.monotonic()-started)
 save("status.json",status);print(json.dumps(status),flush=True)
except Exception as exc:
 status.update(status="failed",error=type(exc).__name__+": "+str(exc),seconds=time.monotonic()-started)
 save("status.json",status);(O/"traceback.txt").write_text(traceback.format_exc(),encoding="utf-8");raise
