import collections,hashlib,importlib.metadata,json,pathlib,re,sys
from common import L,B,ORIGINAL,load,save,exercise
manifest=json.loads((L/"baseline_manifest.json").read_text(encoding="utf-8"))
mismatches=[]
snapshot_mismatches=[]
for rel,info in manifest["files"].items():
 for root,out in [(ORIGINAL,mismatches),(B,snapshot_mismatches)]:
  f=root/rel
  if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest()!=info["sha256"]:out.append(rel)
E=load("runs/multidoc_mesh/events.json");rows=json.loads((L/"results/new_extraction_parser_replay.json").read_text(encoding="utf-8"))
# Recover exact raw-to-parsed baseline equality for all four chunks.
parsechecks=[]
for i,e in enumerate(E):
 if e["stage"]!="extraction":continue
 j=max(j for j in range(i) if E[j]["stage"]=="model_call" and "entities" in E[j]["data"].get("schema",{}).get("properties",{}))
 raw=json.loads(E[j]["data"]["output"]);parsed=e["data"]["output"]
 expected=[{"entity_name":x["entity_name"].strip().strip('"').strip("'").upper(),
   "entity_type":x["entity_type"].strip().strip('"').strip("'").upper(),
   "description":x["description"].strip().strip('"').strip("'")} for x in raw["entities"]]
 parsechecks.append({"event_index":i,"entity_fields_preserved":expected==parsed["entities"],
  "raw_entity_count":len(raw["entities"]),"parsed_entity_count":len(parsed["entities"])})
save("results/baseline_parser_equality.json",parsechecks)
# Add protocol and semantic caution metadata to existing exact live call records.
callrows=[]
for f in sorted((L/"model_calls").glob("*.json")):
 r=json.loads(f.read_text(encoding="utf-8"))
 r["request_sha256"]=hashlib.sha256(json.dumps(r["request"],sort_keys=True).encode()).hexdigest()
 r["weights_sha256"]="626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
 f.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
 callrows.append({"name":r["name"],"completed":r.get("completed"),"finish_reason":r.get("finish_reason"),
  "seconds":r["seconds"],"request_sha256":r["request_sha256"],"usage":r.get("usage")})
save("results/live_call_inventory.json",callrows)
save("results/software_environment.json",{"python":sys.version,
 "packages":{p:importlib.metadata.version(p) for p in ["numpy","openai","httpx","fastembed","tiktoken","neo4j","pydantic"]},
 "clock_note":"Wall time descriptive only; server prompt cache and warmup not randomized/disabled",
 "timing_design":"New calls executed serially, fixed order; not a speed benchmark",
 "offline_annotation":"Model-assisted qualitative screening by this assistant, not clinical expert labels"})
manual=json.loads((L/"results/manual_relation_screen.json").read_text(encoding="utf-8"))
for x in manual:x["annotator"]="本助手（非医学专家）的非盲法文本筛查，非独立专家标注"
save("results/manual_relation_screen.json",manual)
# Summarize the selected-sample screen without calling it population precision.
review=[]
for threshold in [.6,.65,.7,.75,.8,.85]:
 retained=[x for x in manual if x["score"]>threshold]
 review.append({"threshold":threshold,"curated_examples_retained":len(retained),
   "same_name_candidates":sum(x["screen_label"]=="同名概念候选" for x in retained),
   "scope":"8 selectively chosen, unblinded, non-expert examples; not precision estimate"})
lex=json.loads((L/"results/lexical_identity_screen.json").read_text(encoding="utf-8"))
save("results/relation_screen_summary.json",{"threshold_examples":review,
 "strict_normalized_name_identity_candidates":sum(x["rule_decision"]=="lexical_identity_candidate" for x in lex),
 "scope":"Identity-only filter misses synonyms and useful non-equivalence relations; not proof of better medical quality"})
report={"original_baseline_files_checked":len(manifest["files"]),"original_baseline_modified":mismatches,
 "snapshot_corruption":snapshot_mismatches,"live_call_count":len(callrows),
 "new_calls_completed":sum(x["completed"] for x in callrows),
 "all_new_calls_stopped_normally":all(x.get("finish_reason")=="stop" for x in callrows),
 "parser_checks":parsechecks,"results_are_single_seed_small_case":True,
 "medical_accuracy_verified":False}
save("results/integrity_verification.json",report)
assert not mismatches and not snapshot_mismatches
assert all(x["entity_fields_preserved"] for x in parsechecks)
assert len(callrows)>=9 and all(x["completed"] for x in callrows)
print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
