"""Bounded JSON output adapter for the actual free local model; preserves upstream parser."""
import asyncio,copy,hashlib,json,pathlib,re,runpy,time
from typing import List
from repro.local_backend import LocalBackend


class CharacterBoundError(ValueError):pass


def reject_saturated_strings(value,schema,path="$"):
 if schema.get("type")=="string" and isinstance(value,str) and len(value)>=schema.get("maxLength",float("inf")):
  raise CharacterBoundError("Model text reached schema character bound at "+path+"; inspect raw response and reprocess explicitly")
 if isinstance(value,dict):
  for k,v in value.items():reject_saturated_strings(v,schema.get("properties",{}).get(k,{}),path+"."+k)
 if isinstance(value,list):
  for i,v in enumerate(value):reject_saturated_strings(v,schema.get("items",{}),path+"["+str(i)+"]")

from repro.upstream_loader import load_functions
class BoundedLocalBackend(LocalBackend):
 def __init__(self,project,emit,cache):
  super().__init__(project,emit);self.call_cache=pathlib.Path(cache);self.call_cache.mkdir(parents=True,exist_ok=True)

 def call(self,system,user,*,limit=700,json_mode=False):
  if json_mode:return super().call(system,user,limit=limit,json_mode=True)
  key=hashlib.sha256(json.dumps(["freeform",system,user,limit],sort_keys=True).encode()).hexdigest()
  path=self.call_cache/(key+".json")
  if path.exists():
   record=json.loads(path.read_text(encoding="utf-8"));self.emit("model_call",{**record,"replayed_exact_cached_request":True});return record["output"]
  start=time.monotonic()
  response=self.client.chat.completions.create(model="qwen-local",
    messages=[{"role":"system","content":system},{"role":"user","content":user}],
    temperature=.1,max_tokens=limit,seed=42,extra_body={"repeat_penalty":1.15})
  ch=response.choices[0];text=ch.message.content or ""
  record={"system":system,"user":user,"output":text,"finish_reason":ch.finish_reason,
    "seconds":time.monotonic()-start,"usage":response.usage.model_dump(),
    "actual_model":json.loads((self.project/"runs/active_model.json").read_text(encoding="utf-8")).get("model")}
  self.emit("model_call",record)
  if not text.strip():raise ValueError("Model returned empty answer")
  if ch.finish_reason!="stop":
   self.emit("debug_output_warning",{"reason":"Freeform answer reached output limit",
     "finish_reason":ch.finish_reason,"policy":"Keep raw incomplete answer for explicit unreviewed debug run"})
  path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
  return text
 def structured(self,system,user,schema,limit=1000):
  active=copy.deepcopy(schema)
  for attempt in range(3):
   try:return self._structured_once(system,user,active,limit=limit)
   except CharacterBoundError as exc:
    if attempt==2:raise
    def widen(obj):
     if isinstance(obj,dict):
      if obj.get("type")=="string" and obj.get("maxLength",0)>0:
       obj["maxLength"]*=2
      for child in obj.values():widen(child)
     elif isinstance(obj,list):
      for child in obj:widen(child)
    widen(active)
    self.emit("schema_reprocess",{"attempt":attempt+1,"reason":str(exc),
     "policy":"At most two explicit schema expansions; output-token and context budgets remain enforced"})
  raise RuntimeError("Unreachable bounded retry state")
 def _structured_once(self,system,user,schema,limit=1000):
  key=hashlib.sha256(json.dumps(["source-repair-v1",json.loads((self.project/"runs/active_model.json").read_text(encoding="utf-8")).get("model"),system,user,schema,limit],sort_keys=True).encode()).hexdigest()
  path=self.call_cache/(key+".json")
  if path.exists():
   record=json.loads(path.read_text(encoding="utf-8"))
   if record.get("finish_reason")!="stop":raise ValueError("Cached response is incomplete")
   reject_saturated_strings(json.loads(record["output"]),schema)
   self.emit("model_call",{**record,"replayed_exact_cached_request":True});return record["output"]
  if self.token_count(system)+self.token_count(user)+self.token_count(json.dumps(schema))+limit+128>4096:
   raise ValueError("Structured request exceeds local context budget; partition input explicitly")
  start=time.monotonic()
  response=self.client.chat.completions.create(model="qwen-local",messages=[
    {"role":"system","content":system},{"role":"user","content":user}],
    response_format={"type":"json_schema","json_schema":{"name":"bounded_output","strict":True,"schema":schema}},
    temperature=.1,max_tokens=limit,seed=42,extra_body={"repeat_penalty":1.15})
  ch=response.choices[0];record={"system":system,"user":user,"schema":schema,"output":ch.message.content or "",
    "finish_reason":ch.finish_reason,"seconds":time.monotonic()-start,"usage":response.usage.model_dump(),"actual_model":json.loads((self.project/"runs/active_model.json").read_text(encoding="utf-8")).get("model")}
  self.emit("model_call",record)
  if ch.finish_reason!="stop":raise ValueError("Bounded output truncated; raw response saved")
  reject_saturated_strings(json.loads(record["output"]),schema);path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
  return record["output"]
 def object(self,system,user):
  string=lambda length:{"type":"string","minLength":1,"maxLength":length}
  if "Convert the source" in system:schema={"type":"object","properties":{"propositions":{"type":"array","items":string(600),"minItems":1,"maxItems":4}},"required":["propositions"],"additionalProperties":False}
  elif "same_topic" in system:schema={"type":"object","properties":{"same_topic":{"type":"boolean"}},"required":["same_topic"],"additionalProperties":False}
  elif "title and summary" in system:schema={"type":"object","properties":{"title":string(80),"summary":string(600)},"required":["title","summary"],"additionalProperties":False}
  else:
   keys=["Symptoms","Patient History","Body Functions","Medication"]
   schema={"type":"object","properties":{k:string(100) for k in keys},"required":keys,"additionalProperties":False}
  return json.loads(self.structured(system,user,schema,limit=550))
 def extract(self,text):
  types=["Disease or Syndrome","Therapeutic or Preventive Procedure","Clinical Attribute","Finding","Physiologic Function","Population Group","Research Activity"]
  string=lambda length:{"type":"string","minLength":1,"maxLength":length}
  entity={"type":"object","properties":{"entity_name":string(140),"entity_type":{"type":"string","enum":types},"description":string(600)},
    "required":["entity_name","entity_type","description"],"additionalProperties":False}
  relation={"type":"object","properties":{"src":string(140),"tgt":string(140),"description":string(600),"strength":{"type":"integer","minimum":1,"maximum":10}},
    "required":["src","tgt","description","strength"],"additionalProperties":False}
  schema={"type":"object","properties":{"entities":{"type":"array","items":entity,"minItems":2,"maxItems":5},
     "relationships":{"type":"array","items":relation,"maxItems":3}},"required":["entities","relationships"],"additionalProperties":False}
  async def complete(**kw):
   instruction=kw["system_prompt"]+" For this small-scale local run return JSON with entities and relationships, maximum 5 entities and 3 relations. Use entity_name, entity_type, description for entities; src, tgt, description, strength for relations. Preserve distinct interventions, intervention arms and implementation settings. Preserve negation, uncertainty and feasibility qualifications. Names must come from the input. The supplied examples illustrate the task; follow the JSON schema for output format."
   data=json.loads(self.structured(instruction,kw["prompt"],schema,limit=1200))
   records=[]
   for e in data["entities"]:records.append('("entity"<|>'+e["entity_name"]+'<|>'+e["entity_type"]+'<|>'+e["description"]+')')
   for r in data["relationships"]:records.append('("relationship"<|>'+r["src"]+'<|>'+r["tgt"]+'<|>'+r["description"]+'<|>'+str(r["strength"])+')')
   return "##".join(records)+"<|COMPLETE|>"
  prompts=runpy.run_path(str(self.project/"upstream/nano_graphrag/prompt.py"))["PROMPTS"]
  ns,binding=load_functions("creat_graph_with_description.py",["clean_str","extract_entities_with_description"],
    {"re":re,"List":List,"PROMPTS":prompts,"openai_complete_if_cache":complete},"working")
  es,rs=asyncio.run(ns["extract_entities_with_description"](text,types))
  return {"entities":es,"relationships":rs,"review_status":"unreviewed","source_binding":binding,
    "adapter":"Actual upstream task/parser; bounded JSON-to-tuple protocol; max5 entities/max3 relations"}
 def relation_call(self,system,user):
  data=json.loads(user);ids=[e["id"] for e in data["user_entities"]]
  refs=[e["id"] for e in data["reference_entities"]]
  string=lambda n:{"type":"string","minLength":1,"maxLength":n}
  schema={"type":"object","properties":{"relationships":{"type":"array","maxItems":3,"items":{
    "type":"object","properties":{"source":{"type":"string","enum":ids},"target":{"type":"string","enum":ids},
      "predicate":string(60),"description":string(600),"reference_ids":{"type":"array","maxItems":2,
        "items":{"type":"string","enum":refs} if refs else {"type":"string","maxLength":0}}},
     "required":["source","target","predicate","description","reference_ids"],"additionalProperties":False}}},
     "required":["relationships"],"additionalProperties":False}
  if not refs:schema["properties"]["relationships"]["items"]["properties"]["reference_ids"]["maxItems"]=0
  return self.structured(system+" Do not return a self relationship.",user,schema,limit=1100)


 def answer(self,question,context):
  data=json.loads(context);ids={n["id"]:"N"+str(i) for i,n in enumerate(data["nodes"])}
  nodes=[{"id":ids[n["id"]],"name":n.get("name",n.get("local_id",n["id"])),
    "context":n.get("context",n.get("description","")),"source_id":n["source_id"]} for n in data["nodes"]]
  within=[];links={}
  for e in data["edges"]:
   if e.get("kind")=="cross_layer_candidate":
    key=(ids[e["source"]],e.get("type","REFERENCE"))
    links.setdefault(key,[]).append(ids[e["target"]])
   else:
    within.append({"source":ids[e["source"]],"target":ids[e["target"]],
      "relation":e.get("description",e.get("predicate",e.get("type","RELATED_TO"))),"source_id":e.get("source_id")})
  relations={"within_layer":within,"cross_layer_candidates":[{"source":k[0],"type":k[1],"targets":v} for k,v in links.items()]}
  full=json.dumps({"nodes":nodes,**relations},ensure_ascii=False,separators=(",",":"))
  system="Answer only from supplied graph evidence. Preserve uncertainty, distinguish studies and cite source_id. Similarity links are candidates and do not prove claims."
  if self.token_count(full)+self.token_count(question)<2700:
   return self.call(system,"QUESTION: "+question+"\\nGRAPH: "+full,limit=600)
  # Finite local context: every selected node is processed; never silently discard evidence.
  batches=[];batch=[]
  for n in nodes:
   candidate=batch+[n]
   text=json.dumps({"nodes":candidate,**relations},ensure_ascii=False,separators=(",",":"))
   if batch and self.token_count(text)>2400:
    batches.append(batch);batch=[n]
   else:batch=candidate
  if batch:batches.append(batch)
  notes=[]
  self.emit("answer_context_partition",{"parts":len(batches),"all_selected_nodes_preserved":len(nodes),
    "adaptation":"Context-budget evidence notes then synthesis; not original paper answer template"})
  for part in batches:
   evidence=json.dumps({"nodes":part,**relations},ensure_ascii=False,separators=(",",":"))
   notes.append(self.call("Extract brief evidence relevant to the question, only using the supplied node descriptions. Relations may refer to nodes in other parts; do not infer missing facts. Preserve source_id.",
     "QUESTION: "+question+"\\nGRAPH PART: "+evidence,limit=250))
  return self.call(system,"QUESTION: "+question+"\\nEVIDENCE NOTES: "+"\\n".join(notes),limit=600)
