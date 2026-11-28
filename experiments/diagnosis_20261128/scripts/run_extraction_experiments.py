import copy,json,pathlib,sys,time
from common import L,B,load,save,call,exercise
E=load("runs/multidoc_mesh/events.json")
chain=json.loads((L/"traces/PMC6031728_complete_chain.json").read_text(encoding="utf-8"))
baseline=chain["entity_call"];prop=chain["proposition_call"]
raw=chain["source_document"]["text"];chunk=chain["chunk"]["text"]
def metrics(record):
 if not record.get("completed"):return {"completed":False}
 try:data=json.loads(record["output"])
 except ValueError:return {"completed":True,"valid_json":False,"finish_reason":record.get("finish_reason")}
 entities=data.get("entities",[])
 return {"completed":True,"valid_json":True,"finish_reason":record.get("finish_reason"),
 "home_exercise_in_entity_names":any(exercise(x.get("entity_name","")) for x in entities),
 "exercise_anywhere_in_entity_records":any("exercise" in json.dumps(x).lower() for x in entities),
 "entity_count":len(entities),"seconds":record.get("seconds"),"entity_names":[x.get("entity_name") for x in entities]}
records=[{"condition":"historical_chunk_baseline","changed_factor":"none; frozen observed result",
 "metrics":metrics({"completed":True,**baseline}),"execution":"historical_actual_model_output_not_new_run"}]
assert baseline["user"].count(chunk)==1
r=call("E1_raw_text_same_extractor",baseline["system"],baseline["user"].replace(chunk,raw),
 schema=baseline["schema"],max_tokens=1200)
records.append({"condition":"raw_text_same_extractor","changed_factor":"input text only: original instead of proposition chunk","metrics":metrics(r),"execution":"new_live_run"})
save("results/extraction_experiments.json",records)
schema=copy.deepcopy(prop["schema"]);schema["properties"]["propositions"]["items"]["maxLength"]=600
p=call("E1_proposition_cap_600",prop["system"],prop["user"],schema=schema,max_tokens=550)
pmetric={"completed":p.get("completed"),"home_exercise":exercise(p.get("output","")),"seconds":p.get("seconds"),"finish_reason":p.get("finish_reason")}
if p.get("completed") and p.get("finish_reason")=="stop":
 try:
  props=json.loads(p["output"])["propositions"];new_chunk="\n".join(props)
  pmetric["lengths"]=[len(x) for x in props]
  pmetric["propositions"]=props
  r=call("E1_cap600_then_same_extractor",baseline["system"],baseline["user"].replace(chunk,new_chunk),
    schema=baseline["schema"],max_tokens=1200)
  records.append({"condition":"proposition_cap600_then_extractor","changed_factor":"proposition char cap 240->600; same source/prompt/entity extractor",
    "proposition_metrics":pmetric,"metrics":metrics(r),"execution":"new_live_run"})
 except (ValueError,KeyError) as exc:pmetric["error"]=str(exc)
save("results/proposition_limit_experiment.json",{"baseline_propositions":chain["chunk"]["propositions"],
 "baseline_lengths":chain["proposition_lengths"],"baseline_home_exercise":False,"cap600":pmetric,
 "interpretation":"One deterministic-seed observation; cap saturation + intervention supports local effect, not universal model conclusion"})
save("results/extraction_experiments.json",records)
print(json.dumps(records,ensure_ascii=False,indent=2),flush=True)
