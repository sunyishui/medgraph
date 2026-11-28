import ast,collections,copy,csv,hashlib,json,math,pathlib,re,sys,time
import numpy as np
from common import L,B,load,save,exercise,tre
from repro.tag_tree import TagTree,cosine
from repro.entity_retrieval import rank_entities,expand_neighbours
E=load("runs/multidoc_mesh/events.json")
R=load("runs/multidoc_mesh/result.json")["result"]
G=load("runs/multidoc_mesh/view_graph.json")
A=load("runs/multidoc_mesh/assembled_graphs.json")["graphs"]
T=load("runs/multidoc_mesh/tag_tree.json")
docs=load("data/multidoc_mesh/top_documents.json")
conditions={"baseline_verified":load("runs/multidoc_mesh/verification.json"),
 "seed":42,"temperature":.1,"repeat_penalty":1.15,"model":"Qwen2.5-3B-Instruct Q4_K_M",
 "embedding_model":"BAAI/bge-small-en-v1.5","embedding_dimension":384,"context_tokens":4096,
 "source_docs":[{"id":d["id"],"chars":len(d["text"]),"scope":d["scope"]} for d in docs],
 "threshold":.6,"initial_entity_limit":5,"entity_name_chars":70,"entity_description_chars":160,
 "proposition_count_limit":4,"proposition_chars_limit":240,"summary_chars_limit":250,
 "generation_limits":{"proposition":550,"entity":1200,"reference_relations":1100,"answer":600,"evidence_notes":250},
 "retrieval":{"mode":"hops","limit":2,"directed":False,"top_n":60}}
save("results/conditions.json",conditions)
# Complete source -> propositions -> prompt -> raw -> parsed -> graph chain.
traces={}
for d in docs:
 chunk_event=next(x for x in E if x["stage"]=="chunks" and x["data"]["document_id"]==d["id"])
 chunk=chunk_event["data"]["result"]["chunks"][0];cid=chunk["id"]
 prop_i=next(i for i,x in enumerate(E) if x["stage"]=="model_call" and x["data"]["system"].startswith("Convert the source") and x["data"]["user"]==d["text"])
 parsed_i=next(i for i,x in enumerate(E) if x["stage"]=="extraction" and x["data"]["chunk_id"]==cid)
 model_i=max(i for i in range(parsed_i) if E[i]["stage"]=="model_call" and "entities" in E[i]["data"].get("schema",{}).get("properties",{}))
 raw=E[model_i]["data"];parsed=E[parsed_i]["data"]["output"]
 entities=[n for n in G["nodes"] if n["layer"]=="top" and n["source_id"]==d["id"]]
 record={"source_document":d,"proposition_event_index_0based":prop_i,"proposition_call":E[prop_i]["data"],
  "chunk":chunk,"entity_event_index_0based":model_i,"entity_call":raw,"parsed":parsed,"graph_nodes":entities,
  "home_exercise_presence":{"source":exercise(d["text"]),"raw_propositions":exercise(E[prop_i]["data"]["output"]),
     "chunk":exercise(chunk["text"]),"extract_prompt":exercise(raw["user"]),"raw_entity_output":exercise(raw["output"]),
     "parsed_entities":exercise(json.dumps(parsed["entities"])),"final_nodes":exercise(json.dumps(entities))},
  "proposition_lengths":[len(p) for p in chunk["propositions"]]}
 traces[d["id"]]=record
 save("traces/"+d["id"]+"_complete_chain.json",record)
save("traces/complete_event_trace.json",E)
save("traces/retrieval_full_trace.json",R)
save("traces/question_and_answer_calls.json",[{"event_index":i,**x["data"]} for i,x in enumerate(E) if x["stage"]=="model_call" and i>=36])
# Source ID loss through map notes, synthesis and upward refinement.
valid_sources={n["source_id"] for n in G["nodes"]}
def source_metrics(text):
 tokens=re.findall(r"(?i:source[_ ]?id)\s*[:=]\s*([A-Za-z0-9_-]+)",text)
 pmcs=re.findall(r"\bPMC\d+\b",text)
 values=tokens+pmcs
 return {"explicit_source_tokens":values,"valid_tokens":[v for v in values if v in valid_sources],
    "invalid_tokens":[v for v in values if v not in valid_sources],
    "valid_identifier_ratio":sum(v in valid_sources for v in values)/len(values) if values else None,
    "note":"Identifier validity only, not medical entailment"}
source_chain=[]
for i,x in enumerate(E):
 if x["stage"]=="model_call" and i>=42:
  source_chain.append({"event_index":i,"system":x["data"]["system"],"input":x["data"]["user"],
   "output":x["data"]["output"],"metrics":source_metrics(x["data"]["output"])})
save("traces/source_identifier_chain.json",source_chain)
# Full cross-layer candidate export with entity definitions and original provenance.
nodes={n["id"]:n for n in G["nodes"]}
rows=[]
for e in G["edges"]:
 if e.get("kind")!="cross_layer_candidate":continue
 a,b=nodes[e["source"]],nodes[e["target"]]
 rows.append({"source_id":a["id"],"source_name":a.get("name",a.get("local_id")),"source_layer":a["layer"],
  "source_types":" | ".join(a["types"]),"source_description":a.get("context",""),"source_document":a["source_id"],
  "target_id":b["id"],"target_name":b.get("name",b.get("local_id")),"target_layer":b["layer"],
  "target_types":" | ".join(b["types"]),"target_description":b.get("context",""),"target_document":b["source_id"],
  "relation":e["type"],"cosine":e["similarity"],"matching_policy":e.get("matching_policy"),"medical_review":"not_expert_verified"})
with (L/"results/all_161_cross_layer_links.csv").open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
save("results/all_161_cross_layer_links.json",rows)
# Possible truncation: separate display ellipsis from actual schema-bounded text.
length_rows=[];abnormal=[]
for i,x in enumerate(E):
 if x["stage"]!="model_call" or not x["data"].get("schema"):continue
 call=x["data"]
 try:obj=json.loads(call["output"])
 except Exception:continue
 def walk(value,schema,path):
  if isinstance(value,str):
   cap=schema.get("maxLength")
   length_rows.append({"event_index":i,"path":path,"length":len(value),"schema_maxLength":cap,
    "at_limit":cap is not None and len(value)>=cap,"text":value,"finish_reason":call["finish_reason"]})
   if re.search(r"[\ufffd\x00-\x08\x0b\x0c]",value):abnormal.append({"event":i,"path":path,"text":value})
  elif isinstance(value,dict):
   for k,v in value.items():walk(v,schema.get("properties",{}).get(k,{}),path+"."+k)
  elif isinstance(value,list):
   for k,v in enumerate(value):walk(v,schema.get("items",{}),path+"["+str(k)+"]")
 walk(obj,call["schema"],"output")
with (L/"results/schema_length_audit.csv").open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(length_rows[0]));w.writeheader();w.writerows(length_rows)
save("results/text_abnormalities.json",{"replacement_or_control_characters":abnormal,
 "at_limit_count":sum(x["at_limit"] for x in length_rows),"at_limit_fields":[x for x in length_rows if x["at_limit"]],
 "display_only_truncation":"render_multidoc_graph.py uses label.slice(0,30)+'…'; full node name stays in JSON and tooltip",
 "causality_warning":"At character limit suggests schema pressure but does not by itself prove a grammatical error was caused by the cap"})
# Greedy path provenance and TRE eligibility.
target=next(n for n in G["nodes"] if n["layer"]=="top" and n.get("name")=="TIME-RESTRICTED EATING")
selected_gid=R["route"]["graph_id"]
save("results/tre_first_loss.json",{"tre_node":target,"selected_graph":selected_gid,
 "tre_in_selected_view":target["id"] in {n["id"] for n in A[selected_gid]["nodes"]},
 "tre_in_ranked_entities":target["id"] in {n["id"] for n in R["ranked_entities"]},
 "tre_in_expanded_nodes":target["id"] in {n["id"] for n in R["neighbourhood"]["nodes"]},
 "tre_in_context":target["id"] in {n["id"] for n in R["context"]["nodes"]},
 "tre_in_initial_answer":tre(R["initial_response"]),"tre_in_final_answer":tre(R["response"]),
 "parent_summary":T["nodes"][R["route"]["path"][0]["node_id"]]["tags"],"route":R["route"]})
# Small structural tests of dynamic quantile threshold and category mixing.
class FloorTree(TagTree):
 def __init__(self,*args,min_similarity=.5,**kwargs):super().__init__(*args,**kwargs);self.min_similarity=min_similarity
 # Only change pair comparisons below floor; use exact baseline build on copies of source with one-line floor.
tree_source=(B/"repro/tag_tree.py").read_text(encoding="utf-8")
new_source=tree_source.replace('threshold=ordered[retained-1][0]','threshold=max(ordered[retained-1][0], self.min_similarity)')
ns={};exec(compile(new_source,"tag_tree_floor_experiment.py","exec"),ns)
FloorClass=ns["TagTree"]
structure=[]
for c in [-1.,0.,.1,.8]:
 vecs={"topic: A":[1.,0.],"topic: B":[c,math.sqrt(max(0.,1-c*c))],"topic: merged":[1.,1.]}
 embed=lambda s:vecs[s]
 base=TagTree(embed,lambda xs:{"topic":"merged"}).build({"a":{"topic":"A"},"b":{"topic":"B"}})
 floor=FloorClass(embed,lambda xs:{"topic":"merged"});floor.min_similarity=.5;floor.build({"a":{"topic":"A"},"b":{"topic":"B"}})
 structure.append({"pair_cosine":c,"baseline_roots":len(base.roots),"floor_0_5_roots":len(floor.roots),
  "baseline_events":base.events,"floor_events":floor.events})
v={"Symptoms: A":[1,0],"Medication: B":[0,1],"Symptoms: B":[0,1],"Medication: A":[1,0]}
t=TagTree(lambda s:v[s],lambda xs:{"fixture":"only"})
ta={"Symptoms":"A","Medication":"B"};same=ta.copy();swapped={"Symptoms":"B","Medication":"A"}
category={"baseline_cross_all_aligned":t.similarity(ta,same),"baseline_cross_all_swapped":t.similarity(ta,swapped),
 "same_category_aligned":1.,"same_category_swapped":0.,
 "scope":"Explicit synthetic vectors test code behavior; no clinical performance claim"}
save("results/tag_tree_structural_tests.json",{"floor_tests":structure,"category_mixing":category})
# AST code locations for reports.
paths=["repro/document_chunking.py","repro/bounded_local_backend.py","repro/cross_layer.py",
 "repro/graph_assembly.py","repro/tag_tree.py","repro/entity_retrieval.py","repro/retrieval_pipeline.py",
 "repro/reference_relations.py","upstream/utils.py","upstream/retrieve.py","upstream/run.py","upstream/creat_graph.py"]
locations={}
for path in paths:
 root=ast.parse((B/path).read_text(encoding="utf-8"))
 locations[path]={n.name:n.lineno for n in ast.walk(root) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
save("results/code_locations.json",locations)
summary={"home_first_loss":traces["PMC6031728"]["home_exercise_presence"],
 "proposition_lengths":traces["PMC6031728"]["proposition_lengths"],
 "citation_chain":[{"event":x["event_index"],"metrics":x["metrics"]} for x in source_chain],
 "cross_links":len(rows),"at_length_limit":sum(x["at_limit"] for x in length_rows),
 "tre_context_contains_node":target["id"] in {n["id"] for n in R["context"]["nodes"]},
 "tag_tests":category}
save("results/offline_diagnosis_summary.json",summary)
print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
