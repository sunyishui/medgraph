import collections,csv,json,math,os,pathlib,re,sys,time
import numpy as np
from common import L,B,ORIGINAL,load,save,tre,exercise
from repro.tag_tree import TagTree,cosine
from repro.entity_retrieval import rank_entities,expand_neighbours
E=load("runs/multidoc_mesh/events.json");R=load("runs/multidoc_mesh/result.json")["result"]
A=load("runs/multidoc_mesh/assembled_graphs.json")["graphs"];T=load("runs/multidoc_mesh/tag_tree.json")
question=E[40]["data"]["user"]
nodes={}
for g in A.values():
 for n in g["nodes"]:nodes[n["id"]]=n
os.environ["HF_HOME"]=str(L/"cache/huggingface");os.environ["HF_HUB_OFFLINE"]="1"
from fastembed import TextEmbedding
m=TextEmbedding("BAAI/bge-small-en-v1.5",cache_dir=str(ORIGINAL/"cache/fastembed"),threads=1)
embed=lambda text:next(iter(m.embed([text]))).tolist()
qv=embed(question)
tree=TagTree(embed,lambda ts:None)
from repro.tag_tree import TagNode
tree.nodes={k:TagNode(**v) for k,v in T["nodes"].items()};tree.roots=T["roots"]
leaf_scores=sorted([{"graph_id":n.graph_id,"leaf":k,"score":tree.similarity(E[40]["data"] and json.loads(E[40]["data"]["output"]),n.tags)}
 for k,n in tree.nodes.items() if n.graph_id],key=lambda x:(-x["score"],x["graph_id"]))
query_tags=json.loads(E[40]["data"]["output"])
route=tree.route(query_tags)
save("results/query_tag_pair_matrix.json",{"query_tags":query_tags,"leaf_scores":leaf_scores,
 "route_recomputed":route,"historical_route":R["route"],
 "actual_leaf_pair_score":tree.similarity(*[n.tags for n in tree.nodes.values() if n.graph_id])})
contexts={};retrieval_rows=[]
for mode,chosen in [("single_path",[R["route"]["graph_id"]]),("dual_path",[x["graph_id"] for x in leaf_scores[:2]]),("all_upper",sorted(A))]:
 start=time.monotonic();selected_nodes={};edges={};details=[]
 for gid in chosen:
  g=A[gid];seeds=set(g["seed_node_ids"])
  ranked=rank_entities(qv,[n for n in g["nodes"] if n["id"] in seeds],60)
  neighborhood=expand_neighbours([n["id"] for n in ranked],g["edges"],mode="hops",limit=2,directed=False)
  ids={n["id"] for n in neighborhood["nodes"]}
  for n in g["nodes"]:
   if n["id"] in ids:selected_nodes[n["id"]]=n
  for edge in neighborhood["edges"]:
   key=json.dumps(edge,sort_keys=True);edges[key]=edge
  details.append({"graph_id":gid,"ranked":ranked,"neighbourhood":neighborhood})
 context={"nodes":list(selected_nodes.values()),"edges":list(edges.values())}
 contexts[mode]=context
 row={"mode":mode,"selected_graphs":len(chosen),"nodes":len(selected_nodes),"edges":len(edges),
 "tre_node_in_context":any(n.get("local_id")=="TIME-RESTRICTED EATING" for n in selected_nodes.values()),
 "home_exercise_entity_in_context":any(exercise(n.get("local_id","")) for n in selected_nodes.values()),
 "all_top_entities_coverage":sum(n["layer"]=="top" for n in selected_nodes.values())/8,
 "seconds":time.monotonic()-start,"details":details}
 retrieval_rows.append(row)
 save("traces/retrieval_"+mode+".json",{"row":row,"context":context})
save("results/retrieval_policy_offline.json",{"rows":retrieval_rows,
 "dual_equals_all":{n["id"] for n in contexts["dual_path"]["nodes"]}=={n["id"] for n in contexts["all_upper"]["nodes"]},
 "note":"Only two upper graphs: dual and all are identical policies on this data, not independent confirmations"})
# Fair-budget context rendering for paired live runs. Prioritize user nodes, then supporting nodes.
import tiktoken
enc=tiktoken.get_encoding("cl100k_base")
formatted={}
for mode,context in contexts.items():
 ordered=sorted(context["nodes"],key=lambda n:({"top":0,"middle":1,"bottom":2}[n["layer"]],n["id"]))
 names={n["id"]:"N"+str(i) for i,n in enumerate(ordered)}
 packed=[];kept=set();budget=2200
 for n in ordered:
  value={"id":names[n["id"]],"name":n.get("name",n.get("local_id")),"context":n.get("context",""),"source_id":n["source_id"],"layer":n["layer"]}
  if len(enc.encode(json.dumps({"nodes":packed+[value]},ensure_ascii=False)))>budget:continue
  packed.append(value);kept.add(n["id"])
 formatted[mode]={"context":json.dumps({"nodes":packed},ensure_ascii=False,separators=(",",":")),
  "tokens":len(enc.encode(json.dumps({"nodes":packed},ensure_ascii=False))),"context_budget_tokens":budget,
  "kept_nodes":len(kept),"excluded_nodes_by_budget":len(ordered)-len(kept),
  "kept_upper":[n["name"] for n in packed if n["layer"]=="top"],
  "note":"Common node-evidence renderer for all new arms; graph edges remain in trace. Not identical to historical map-reduce answer adapter."}
save("results/fair_budget_contexts.json",{"question":question,"contexts":formatted})
# Relative threshold effects with exact same saved vectors; labels are uncalibrated scores.
threshold_rows=[]
pairs=[]
for a in nodes.values():
 if a["layer"] not in {"top","middle"}:continue
 lower="middle" if a["layer"]=="top" else "bottom"
 for b in nodes.values():
  if b["layer"]!=lower:continue
  same=set(a["types"])==set(b["types"])
  s=cosine(a["embedding"],b["embedding"])
  pairs.append((a,b,s,same))
for threshold in [.5,.6,.65,.7,.75,.8,.85,.9]:
 for layer in ["top","middle"]:
  subset=[p for p in pairs if p[0]["layer"]==layer]
  kept=[p for p in subset if p[2]>threshold and (p[3] if layer=="top" else True)]
  literal=[p for p in subset if p[2]>threshold and p[3]]
  threshold_rows.append({"source_layer":layer,"threshold":threshold,"retained_links":len(kept),
    "literal_equal_type_links":len(literal),"candidate_pairs":len(subset)})
save("results/threshold_sweep.json",threshold_rows)
# Name-only embedding input ablation; same BGE model, not an embedding-model comparison.
for n in nodes.values():n["_name_only"]=embed(n.get("name",n.get("local_id",n["id"])))
ablation=[]
for threshold in [.6,.7,.8]:
 selected=[p for p in pairs if p[0]["layer"]=="middle"]
 old=sum(p[2]>threshold for p in selected)
 new=sum(cosine(p[0]["_name_only"],p[1]["_name_only"])>threshold for p in selected)
 ablation.append({"threshold":threshold,"name_type_context_links":old,"name_only_links":new,
  "changed_factor":"Embedding input fields only; same model/records",
  "quality_status":"Counts alone do not determine precision"})
save("results/embedding_input_ablation.json",ablation)
# Lexical equality is a strict concept-identity screen, not validation of all relations.
def norm(s):return re.sub(r"[^a-z0-9]","",s.lower())
lex=[]
for a,b,s,same in pairs:
 if a["layer"]=="middle" and s>.6:
  exact=norm(a.get("name",a.get("local_id","")))==norm(b.get("name",b.get("local_id","")))
  lex.append({"source":a.get("name",a.get("local_id")),"target":b.get("name",b.get("local_id")),
    "cosine":s,"rule_decision":"lexical_identity_candidate" if exact else "needs_relation_review",
    "basis":"Normalized preferred-name equality only, no synonym or medical entailment assessment"})
save("results/lexical_identity_screen.json",lex)
# Absolute floor on actual leaf tags does not automatically repair greedy routing.
actual_floor=[]
tags={n.graph_id:n.tags for n in tree.nodes.values() if n.graph_id}
src=(B/"repro/tag_tree.py").read_text(encoding="utf-8").replace('threshold=ordered[retained-1][0]','threshold=max(ordered[retained-1][0], self.min_similarity)')
ns={};exec(compile(src,"floor_actual.py","exec"),ns)
for floor in [0.,.5,.7,.9]:
 tr=ns["TagTree"](embed,lambda xs:T["nodes"][T["roots"][0]]["tags"]);tr.min_similarity=floor;tr.build(tags)
 selected=tr.route(query_tags)
 actual_floor.append({"floor":floor,"roots":len(tr.roots),"node_count":len(tr.nodes),"selected_graph":selected["graph_id"],
   "tre_graph_selected":"acb3617a" in selected["graph_id"]})
save("results/actual_tag_floor_experiment.json",actual_floor)
# Sparse manual screening examples, explicitly not clinical gold.
manual=[]
examples={
 ("HYPERTENSION","Hypertension"):("同名概念候选","名称相同，可作为词汇等价候选，仍需确认具体上下文"),
 ("HYPERTENSION","Blood Pressure"):("普通语义相关，非等价","疾病与生理测量指标不同；血压说明不是高血压的同名定义"),
 ("HYPERTENSION","Diet"):("干预主题相关，非等价","疾病与饮食概念类别不同，不能仅凭余弦相似度当作定义"),
 ("PHARMACOLOGICAL TREATMENT","Diet"):("缺少直接定义依据","药物治疗和饮食不是同名概念，当前文本不足以支持定义边"),
 ("AMERICAN DIET","Diet"):("可能上下位，待复核","饮食模式与一般饮食可能有上下位关系，但不是实体等价"),
 ("LIFESTYLE CHANGES","Hypertension"):("主题相关，非等价","生活方式改变与疾病不是同一概念"),
 ("DASH DIET","Diet, Sodium-Restricted"):("相关或可能上下位，待复核","DASH模式与限钠饮食不能直接视为同义；需要领域核验"),
 ("SODIUM REDUCTION","Sodium Chloride, Dietary"):("相关操作与对象，非等价","减少摄入这一操作与膳食盐这一对象不同")}
for a,b,s,same in pairs:
 key=(a.get("name",a.get("local_id")),b.get("name",b.get("local_id")))
 if key in examples and a["layer"]=="middle" and s>.6:
  label,basis=examples[key]
  manual.append({"source":key[0],"target":key[1],"score":s,"screen_label":label,"basis":basis,
     "annotator":"本助手（非医学专家）的非盲法文本筛查，非独立专家标注","medical_gold_standard":False})
save("results/manual_relation_screen.json",manual)
print(json.dumps({"retrieval":[{k:v for k,v in r.items() if k!="details"} for r in retrieval_rows],
 "thresholds":threshold_rows,"embedding_input_ablation":ablation,"actual_floors":actual_floor,
 "manual_examples":len(manual)},ensure_ascii=False,indent=2),flush=True)
