import collections,json,pathlib
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/multidoc_mesh"
g=json.loads((O/"view_graph.json").read_text(encoding="utf-8"))
nodes={n["id"]:n for n in g["nodes"]};missing=[e for e in g["edges"] if e["source"] not in nodes or e["target"] not in nodes]
if missing:raise ValueError("Graph contains missing endpoints")
adj=collections.defaultdict(list)
for e in g["edges"]:
 if e.get("kind")=="cross_layer_candidate":adj[e["source"]].append(e["target"])
paths=[]
for i,n in nodes.items():
 if n["layer"]!="top":continue
 for m in adj[i]:
  if nodes[m]["layer"]!="middle":continue
  for b in adj[m]:
   if nodes[b]["layer"]=="bottom":
    paths.append([{"name":nodes[x].get("name",nodes[x].get("local_id")),"source_id":nodes[x]["source_id"],"layer":nodes[x]["layer"]} for x in [i,m,b]])
report={"node_counts":dict(collections.Counter(n["layer"] for n in nodes.values())),
 "edge_counts":dict(collections.Counter(e.get("type","WITHIN_LAYER") for e in g["edges"])),
 "source_documents":{l:sorted({n["source_id"] for n in nodes.values() if n["layer"]==l}) for l in ["top","middle"]},
 "missing_endpoints":len(missing),"actual_three_layer_path_count":len(paths),"example_paths":paths[:12],
 "semantic_accuracy_verified":False,"method":"Actual LLM-built user/reference graphs with public MeSH terminology graph"}
(O/"graph_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in ["node_counts","edge_counts","actual_three_layer_path_count","missing_endpoints"]},ensure_ascii=False))
