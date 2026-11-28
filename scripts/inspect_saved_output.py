"""Inspect saved real outputs offline; never creates a graph or calls a model."""
import ast,collections,hashlib,json,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
run=P/"runs/native_upstream_3b"
d=json.loads((run/"extraction.json").read_text(encoding="utf-8"))
es=d["entities"];rs=d["relationships"]
by=collections.defaultdict(list)
for i,e in enumerate(es):by[e["entity_name"]].append({"index":i,"type":e["entity_type"]})
names=set(by)
sources={}
for rel in ["working/creat_graph_with_description.py","upstream/three_layer_import.py","upstream/utils.py","upstream/retrieve.py","repro/tag_tree.py"]:
    path=P/rel; raw=path.read_bytes(); tree=ast.parse(raw.decode("utf-8-sig"))
    sources[rel]={"sha256":hashlib.sha256(raw).hexdigest(),"functions":{n.name:n.lineno for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}}
report={"scope":"Offline inspection of saved real model output, not new extraction or semantic approval",
"document":d["source_document"]["id"],"entity_records":len(es),"unique_exact_names":len(by),"relationship_records":len(rs),
"duplicate_names":{k:v for k,v in by.items() if len(v)>1},
"type_conflicts":{k:v for k,v in by.items() if len({x["type"] for x in v})>1},
"invalid_endpoints":[{"index":i,"source":r["src"],"target":r["tgt"]} for i,r in enumerate(rs) if r["src"] not in names or r["tgt"] not in names],
"semantic_status":"Not established; this inspection cannot approve medical statements",
"code_locations":sources}
out=P/"runs/offline_code_walkthrough";out.mkdir(exist_ok=True)
(out/"saved_output_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in ["entity_records","unique_exact_names","relationship_records","invalid_endpoints"]},ensure_ascii=False))
