"""Control experiment: actual upstream extraction prompt and parser, local model only."""
import asyncio,json,pathlib,runpy,sys,time,re
from typing import List
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from openai import AsyncOpenAI
from repro.prepare_working import prepare_working_copy
from repro.upstream_loader import load_functions
O=P/"runs/native_upstream_3b";O.mkdir(exist_ok=True)
cfg=json.loads((P/".local_config.json").read_text());doc=json.loads((P/"data/open_papers/PMC6031728.json").read_text())
prepare_working_copy(O/"upstream_changes.patch")
prompts=runpy.run_path(str(P/"upstream/nano_graphrag/prompt.py"))["PROMPTS"]
types=["Disease or Syndrome","Therapeutic or Preventive Procedure","Clinical Attribute","Finding","Physiologic Function","Population Group","Research Activity"]
client=AsyncOpenAI(api_key=cfg["llm_api_key"],base_url="http://127.0.0.1:8768/v1",timeout=240,max_retries=0)
calls=[]
async def complete(**kwargs):
 start=time.monotonic()
 messages=[{"role":"system","content":kwargs["system_prompt"]},{"role":"user","content":kwargs["prompt"]}]
 response=await client.chat.completions.create(model="qwen-local",messages=messages,temperature=.2,max_tokens=1500,seed=42,extra_body={"repeat_penalty":1.15})
 call={"source_requested_model":kwargs["model"],"actual_weights":"Qwen2.5-3B-Instruct Q4_K_M","messages":messages,"response":response.choices[0].message.content,
 "finish_reason":response.choices[0].finish_reason,"seconds":time.monotonic()-start,"usage":response.usage.model_dump(),"cache":False,
 "protocol":"Native upstream tuple prompt; no JSON schema, no added evidence-quote task, no removed examples"}
 calls.append(call);(O/"model_calls.json").write_text(json.dumps(calls,ensure_ascii=False,indent=2),encoding="utf-8")
 if call["finish_reason"]!="stop":raise RuntimeError("Native upstream response truncated; do not promote to graph")
 return call["response"]
async def main():
 ns,binding=load_functions("creat_graph_with_description.py",["clean_str","extract_entities_with_description"],
  {"re":re,"List":List,"PROMPTS":prompts,"openai_complete_if_cache":complete},"working")
 es,rs=await ns["extract_entities_with_description"](doc["text"],types)
 names={e["entity_name"] for e in es}
 invalid=[r for r in rs if r["src"] not in names or r["tgt"] not in names]
 result={"status":"requires_manual_review" if es and rs and not invalid else "failed_structural_checks",
 "source_binding_model":"Qwen2.5-3B-Instruct Q4_K_M","source_document":doc,"source_binding":binding,
 "entities":es,"relationships":rs,"invalid_endpoints":invalid,"real_model_calls":len(calls),
 "scope":"Native upstream prompt control, not a complete three-layer reproduction"}
 (O/"extraction.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"status":result["status"],"entities":len(es),"relationships":len(rs),"invalid_endpoints":len(invalid)},ensure_ascii=False),flush=True)
asyncio.run(main())

