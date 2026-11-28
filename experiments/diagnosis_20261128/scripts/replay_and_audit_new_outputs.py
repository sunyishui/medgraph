import asyncio,copy,json,pathlib,re,runpy,sys
from typing import List
from common import L,B,load,save,exercise
from repro.upstream_loader import load_functions
chain=json.loads((L/"traces/PMC6031728_complete_chain.json").read_text(encoding="utf-8"))
rows=[]
for f in sorted((L/"model_calls").glob("E1_*.json")):
 r=json.loads(f.read_text(encoding="utf-8"))
 if not r.get("completed"):continue
 try:data=json.loads(r["output"])
 except ValueError:continue
 if "entities" not in data:continue
 records=['("entity"<|>'+e["entity_name"]+'<|>'+e["entity_type"]+'<|>'+e["description"]+')' for e in data["entities"]]
 records+=['("relationship"<|>'+e["src"]+'<|>'+e["tgt"]+'<|>'+e["description"]+'<|>'+str(e["strength"])+')' for e in data.get("relationships",[])]
 response="##".join(records)+"<|COMPLETE|>"
 async def replay(**kwargs):return response
 prompts=runpy.run_path(str(B/"upstream/nano_graphrag/prompt.py"))["PROMPTS"]
 ns,_=load_functions("creat_graph_with_description.py",["clean_str","extract_entities_with_description"],
  {"re":re,"List":List,"PROMPTS":prompts,"openai_complete_if_cache":replay},"working")
 es,rs=asyncio.run(ns["extract_entities_with_description"]("Replay actual recorded model result; no new inference"))
 names={e["entity_name"] for e in es}
 row={"condition":f.stem,"entities":es,"relationships":rs,
  "parsing_replay":"Real saved model output -> same JSON-to-tuple adapter -> frozen upstream parser",
  "raw_entity_count":len(data["entities"]),"parsed_entity_count":len(es),
  "home_exercise_name_probe":any(exercise(e["entity_name"]) for e in es),
  "home_exercise_any_entity_field_probe":any(exercise(json.dumps(e)) for e in es),
  "generic_exercise_any_field_probe":any("exercise" in json.dumps(e).lower() for e in es),
  "invalid_relationship_endpoints":[e for e in rs if e["src"] not in names or e["tgt"] not in names]}
 rows.append(row)
save("results/new_extraction_parser_replay.json",rows)
# Locate CJK anomaly in raw output and matching parsed/final field.
events=load("runs/multidoc_mesh/events.json");graph=load("runs/multidoc_mesh/view_graph.json")
abnormal=[]
for i,event in enumerate(events):
 if event["stage"]!="model_call":continue
 try:d=json.loads(event["data"]["output"])
 except ValueError:continue
 for e in d.get("entities",[]):
  for field in ["entity_name","description"]:
   value=e.get(field,"")
   if re.search(r"[\u3400-\u9fff]",value):
    matching=[n for n in graph["nodes"] if n.get("local_id")==e["entity_name"].upper()]
    abnormal.append({"event_index":i,"raw_entity":e,"field":field,"chars":len(value),
       "codepoints":[hex(ord(c)) for c in value if re.match(r"[\u3400-\u9fff]",c)],
       "input_contains_same_char":any(c in event["data"]["user"] for c in value if re.match(r"[\u3400-\u9fff]",c)),
       "final_nodes":matching,"origin":"Present in raw LLM JSON before tuple parsing"})
save("traces/non_english_character_provenance.json",abnormal)
# New source claim: distinguish real ID from actual intervention mention in cited snippet.
docs=load("data/multidoc_mesh/top_documents.json")+load("data/multidoc_mesh/middle_documents.json")
byid={d["id"]:d for d in docs};citechecks=[]
for f in sorted((L/"model_calls").glob("C[0-3]_*.json")):
 d=json.loads(f.read_text(encoding="utf-8"))
 if not d.get("completed"):continue
 try:claims=json.loads(d["output"])["claims"]
 except (KeyError,ValueError):continue
 for c in claims:
  if re.search("time.restricted eating",c["text"],re.I):
   for source in c["source_ids"]:
    original=byid.get(source)
    mention=bool(original and re.search(r"time.restricted eating|\bTRE\b",original["text"],re.I))
    citechecks.append({"condition":f.stem,"claim":c["text"],"source_id":source,
       "id_exists":source in byid,"cited_input_mentions_TRE":mention,
       "source_excerpt":original["text"] if original else None,
       "scope":"Named-intervention alignment in supplied excerpts, not medical entailment gold"})
save("results/tre_citation_alignment_checks.json",citechecks)
print("Parser replays",[(r["condition"],r["parsed_entity_count"],r["home_exercise_name_probe"]) for r in rows])
