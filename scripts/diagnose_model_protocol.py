"""Protocol diagnostic only; outputs are not promoted to a graph."""
import asyncio,json,pathlib,time
from openai import AsyncOpenAI
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/protocol_diagnostic_3b";O.mkdir(exist_ok=True)
cfg=json.loads((P/".local_config.json").read_text());doc=json.loads((P/"data/open_papers/PMC6031728.json").read_text())
source=doc["paragraphs"][-1]
prompt="Extract the medical entities and directed relationships stated in TEXT. Do not add facts. Return JSON with an entities array (name, type, context) and a relationships array (source, predicate, target). Keep descriptions short.\nTEXT:\n"+source
client=AsyncOpenAI(api_key=cfg["llm_api_key"],base_url="http://127.0.0.1:8768/v1",timeout=120,max_retries=0)
async def main():
 out=[]
 for mode in ["plain","json_object"]:
  start=time.monotonic();kwargs={}
  if mode=="json_object":kwargs["response_format"]={"type":"json_object"}
  response=await client.chat.completions.create(model="qwen-local",messages=[{"role":"user","content":prompt}],
    temperature=.2,max_tokens=500,seed=42,extra_body={"repeat_penalty":1.15},**kwargs)
  d={"mode":mode,"source":source,"source_doi":doc["doi"],"prompt":prompt,"response":response.choices[0].message.content,
     "finish_reason":response.choices[0].finish_reason,"seconds":time.monotonic()-start,"diagnostic_only":True}
  out.append(d);(O/"results.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
  print(json.dumps(d,ensure_ascii=False),flush=True)
asyncio.run(main())

