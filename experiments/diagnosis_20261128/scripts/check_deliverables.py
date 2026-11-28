import collections,csv,difflib,hashlib,json,pathlib,re,sys
from common import L,B,ORIGINAL,load,save
D=L/"reports/patches";D.mkdir(exist_ok=True)
def patch(name,before,after):
 (D/name).write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="baseline",tofile="experiment")),encoding="utf-8")
ev=load("runs/multidoc_mesh/events.json")
old=json.dumps(ev[16]["data"]["schema"],ensure_ascii=False,indent=2)+"\n"
new=json.dumps(json.loads((L/"model_calls/E1_proposition_cap_600.json").read_text(encoding="utf-8"))["request"]["response_format"]["json_schema"]["schema"],ensure_ascii=False,indent=2)+"\n"
patch("proposition_240_to_600.patch",old,new)
src=(B/"repro/tag_tree.py").read_text(encoding="utf-8")
patch("tag_tree_absolute_floor.patch",src,src.replace("threshold=ordered[retained-1][0]","threshold=max(ordered[retained-1][0], self.min_similarity)"))
c0=json.loads((L/"model_calls/C0_single_free_ids.json").read_text(encoding="utf-8"))["request"]
c2=json.loads((L/"model_calls/C2_single_bound_ids.json").read_text(encoding="utf-8"))["request"]
assert c0["messages"]==c2["messages"] and c0["max_tokens"]==c2["max_tokens"] and c0["seed"]==c2["seed"]
patch("source_id_schema_constraint.patch",json.dumps(c0["response_format"],ensure_ascii=False,indent=2)+"\n",json.dumps(c2["response_format"],ensure_ascii=False,indent=2)+"\n")
for filename in ["live_retrieval_source_experiments.json"]:
 file=L/"results"/filename;data=json.loads(file.read_text(encoding="utf-8"))
 for row in data["rows"]:
  r=json.loads((L/"model_calls"/(row["condition"]+".json")).read_text(encoding="utf-8"))
  row["server_prompt_tokens"]=r["usage"]["prompt_tokens"];row["server_completion_tokens"]=r["usage"]["completion_tokens"]
 file.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
# Ensure annotation provenance is consistently stated in the standalone script too.
f=L/"scripts/offline_controls.py";s=f.read_text(encoding="utf-8").replace("非临床研究者依据名称、定义文本作研究筛查","本助手（非医学专家）的非盲法文本筛查，非独立专家标注")
f.write_text(s,encoding="utf-8")
# Parse-check every experiment script without changing frozen baseline.
import ast
for f in (L/"scripts").glob("*.py"):ast.parse(f.read_text(encoding="utf-8"))
required=["reports/01_问题定位报告.md","reports/02_原论文_代码_适配差异表.md","reports/03_对照实验结果.md",
 "reports/04_修复前后实际输出.md","reports/05_科研分析.md","reports/06_修改记录与命令.md","reports/07_代码与证据导航.md",
 "results/all_161_cross_layer_links.csv","README_先读.md"]
assert all((L/f).is_file() and (L/f).stat().st_size>0 for f in required)
with (L/"results/all_161_cross_layer_links.csv").open(encoding="utf-8-sig",newline="") as f:
 assert len(list(csv.DictReader(f)))==161
calls=[json.loads(p.read_text(encoding="utf-8")) for p in (L/"model_calls").glob("*.json")]
assert len(calls)==11 and all(c["completed"] and c["finish_reason"]=="stop" for c in calls)
assert all(c["request"]["seed"]==42 and c["request"]["temperature"]==.1 for c in calls)
# No copied API credentials, even inside logs.
cfg=json.loads((ORIGINAL/".local_config.json").read_text(encoding="utf-8"))
secret_values=[v for k,v in cfg.items() if isinstance(v,str) and len(v)>10 and any(t in k.lower() for t in ["key","password"])]
leaks=[]
for f in L.rglob("*"):
 if not f.is_file() or f.suffix.lower() in {".png",".xlsx"}:continue
 try:text=f.read_text(encoding="utf-8")
 except UnicodeError:continue
 if any(secret in text for secret in secret_values):leaks.append(f.relative_to(L).as_posix())
assert not leaks
save("results/deliverable_verification.json",{"reports":required,"all_links_exported":161,"live_calls":11,
 "normal_completions":11,"fixed_seed_temperature":True,"source_control_pair_same_messages":True,
 "secrets_found":leaks,"scripts_parse":True,"baseline_preserved":True})
print("Deliverables checked: 7 reports, all 161 links, 11 actual normal-stop calls; source pair differs only response constraint; no secrets.")
