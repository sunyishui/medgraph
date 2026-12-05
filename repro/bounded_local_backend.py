"""Bounded JSON output adapter for the actual free local model; preserves upstream parser."""
import asyncio,hashlib,json,pathlib,re,runpy,time
from typing import List
from repro.local_backend import LocalBackend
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
  key=hashlib.sha256(json.dumps([system,user,schema],sort_keys=True).encode()).hexdigest()
  path=self.call_cache/(key+".json")
  if path.exists():
   record=json.loads(path.read_text(encoding="utf-8"));self.emit("model_call",{**record,"replayed_exact_cached_request":True});return record["output"]
  start=time.monotonic()
  response=self.client.chat.completions.create(model="qwen-local",messages=[
    {"role":"system","content":system},{"role":"user","content":user}],
    response_format={"type":"json_schema","json_schema":{"name":"bounded_output","strict":True,"schema":schema}},
    temperature=.1,max_tokens=limit,seed=42,extra_body={"repeat_penalty":1.15})
  ch=response.choices[0];record={"system":system,"user":user,"schema":schema,"output":ch.message.content or "",
    "finish_reason":ch.finish_reason,"seconds":time.monotonic()-start,"usage":response.usage.model_dump(),"actual_model":json.loads((self.project/"runs/active_model.json").read_text(encoding="utf-8")).get("model")}
  self.emit("model_call",record)
  if ch.finish_reason!="stop":raise ValueError("Bounded output truncated; raw response saved")
  json.loads(record["output"]);path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
  return record["output"]
 def object(self,system,user):
  string=lambda length:{"type":"string","minLength":1,"maxLength":length}
  if "Convert the source" in system:schema={"type":"object","properties":{"propositions":{"type":"array","items":string(240),"minItems":1,"maxItems":4}},"required":["propositions"],"additionalProperties":False}
  elif "same_topic" in system:schema={"type":"object","properties":{"same_topic":{"type":"boolean"}},"required":["same_topic"],"additionalProperties":False}
  elif "title and summary" in system:schema={"type":"object","properties":{"title":string(80),"summary":string(250)},"required":["title","summary"],"additionalProperties":False}
  else:
   keys=["Symptoms","Patient History","Body Functions","Medication"]
   schema={"type":"object","properties":{k:string(100) for k in keys},"required":keys,"additionalProperties":False}
  return json.loads(self.structured(system,user,schema,limit=550))
 def extract(self,text):
  types=["Disease or Syndrome","Therapeutic or Preventive Procedure","Clinical Attribute","Finding","Physiologic Function","Population Group","Research Activity"]
  string=lambda length:{"type":"string","minLength":1,"maxLength":length}
  entity={"type":"object","properties":{"entity_name":string(70),"entity_type":{"type":"string","enum":types},"description":string(160)},
    "required":["entity_name","entity_type","description"],"additionalProperties":False}
  relation={"type":"object","properties":{"src":string(70),"tgt":string(70),"description":string(160),"strength":{"type":"integer","minimum":1,"maximum":10}},
    "required":["src","tgt","description","strength"],"additionalProperties":False}
  schema={"type":"object","properties":{"entities":{"type":"array","items":entity,"minItems":2,"maxItems":5},
     "relationships":{"type":"array","items":relation,"maxItems":3}},"required":["entities","relationships"],"additionalProperties":False}
  async def complete(**kw):
   instruction=kw["system_prompt"]+" For this small-scale local run return JSON with entities and relationships, maximum 5 entities and 3 relations. Use entity_name, entity_type, description for entities; src, tgt, description, strength for relations. Names must come from the input. The supplied examples illustrate the task; follow the JSON schema for output format."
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
      "predicate":string(60),"description":string(160),"reference_ids":{"type":"array","maxItems":2,
        "items":{"type":"string","enum":refs} if refs else {"type":"string","maxLength":0}}},
     "required":["source","target","predicate","description","reference_ids"],"additionalProperties":False}}},
     "required":["relationships"],"additionalProperties":False}
  if not refs:schema["properties"]["relationships"]["items"]["properties"]["reference_ids"]["maxItems"]=0
  return self.structured(system+" Do not return a self relationship.",user,schema,limit=1100)


 def answer(self,question,context):
  from repro.source_bound_answer import SourceBoundAnswer
  self._source_answer=SourceBoundAnswer(self)
  return self._source_answer.answer(question,context)

 def refine(self,prompt):
  if not hasattr(self,"_source_answer"):
   raise ValueError("Answer must run before source-bound refinement")
  return self._source_answer.refine(prompt)
