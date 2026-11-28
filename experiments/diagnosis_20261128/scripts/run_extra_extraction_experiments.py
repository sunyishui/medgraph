import copy,json,re
from common import L,load,save,call
trace=json.loads((L/"traces/PMC6031728_complete_chain.json").read_text(encoding="utf-8"))
base=trace["entity_call"];raw=trace["source_document"]["text"];old=trace["chunk"]["text"]
# Prompt-only change on the original text, compare to E1_raw_text_same_extractor.
system=base["system"]+" Preserve distinct interventions and intervention groups as explicit entities, including their delivery setting. Do not collapse multiple interventions into only a generic study or research-activity entity."
prompt=base["user"].replace(old,raw)
p=call("E1_raw_prompt_intervention_focus",system,prompt,schema=base["schema"],max_tokens=1200)
# Entity budget is one experimental factor expressed consistently in prompt and schema.
schema=copy.deepcopy(base["schema"]);schema["properties"]["entities"]["maxItems"]=10
r=call("E1_raw_entity_budget10",base["system"].replace("maximum 5 entities","maximum 10 entities"),
 prompt,schema=schema,max_tokens=1200)
save("results/additional_extraction_conditions.json",{
 "prompt_focus":{"call":"E1_raw_prompt_intervention_focus","changed_factor":"intervention-preserving instruction only; compare raw baseline"},
 "budget10":{"call":"E1_raw_entity_budget10","changed_factor":"entity-count budget 5->10 (schema and corresponding instruction); same raw input/output token cap"},
 "completed":[p.get("completed"),r.get("completed")],
 "warning":"No claim of statistical/general model effect from these single-seed probes"})
