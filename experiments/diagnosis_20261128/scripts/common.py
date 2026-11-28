import json,pathlib,sys,time,hashlib
L=pathlib.Path(__file__).resolve().parents[1];B=L/"baseline";ORIGINAL=pathlib.Path(r"D:\ChatGPT\Projects\医疗\MedGraphRAG复现")
sys.path.insert(0,str(B))
def load(rel):return json.loads((B/rel).read_text(encoding="utf-8"))
def save(rel,obj):
 p=L/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def exercise(text):
 import re
 return bool(re.search(r"home[- ]based\s+(?:physical\s+)?exercise|home\s+exercise",text,re.I))
def tre(text):
 import re
 return bool(re.search(r"time[- ]restricted\s+eating|\bTRE\b",text,re.I))
def citations(text):
 import re
 return re.findall(r"\bPMC\d+\b|(?i:source[_ ]?id)\s*[:=]\s*([A-Za-z0-9_-]+)",text)
def api():
 import httpx
 from openai import OpenAI
 cfg=json.loads((ORIGINAL/".local_config.json").read_text(encoding="utf-8"))
 return OpenAI(api_key=cfg["llm_api_key"],base_url="http://127.0.0.1:8768/v1",
   timeout=240,max_retries=0,http_client=httpx.Client(trust_env=False))
def call(name,system,user,*,schema=None,max_tokens=600,seed=42):
 path=L/"model_calls"/(name+".json")
 start=time.monotonic()
 request={"model":"qwen-local","messages":[{"role":"system","content":system},{"role":"user","content":user}],
  "temperature":.1,"max_tokens":max_tokens,"seed":seed,"extra_body":{"repeat_penalty":1.15}}
 if schema is not None:request["response_format"]={"type":"json_schema","json_schema":{"name":"bounded_output","strict":True,"schema":schema}}
 if path.exists():
  record=json.loads(path.read_text(encoding="utf-8"))
  if record.get("completed"):
   if record.get("request")!=request:raise ValueError("Condition name already has a different request; use a new condition name")
   print("CACHE REPLAY",name,"(original inference time retained, not a new timing)",flush=True)
   return record
 record={"name":name,"request":request,"completed":False,"model_weights":"Qwen2.5-3B-Instruct Q4_K_M"}
 try:
  r=api().chat.completions.create(**request);c=r.choices[0]
  record.update(output=c.message.content or "",finish_reason=c.finish_reason,usage=r.usage.model_dump(),completed=True)
 except Exception as e:record["error"]=type(e).__name__+": "+str(e)
 record["seconds"]=time.monotonic()-start
 save("model_calls/"+name+".json",record)
 print("CALL",name,record.get("finish_reason",record.get("error")),round(record["seconds"],2),flush=True)
 return record
