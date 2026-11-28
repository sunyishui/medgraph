import asyncio,difflib,hashlib,json,pathlib,re,runpy,sys,time
from typing import List
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from openai import AsyncOpenAI
from repro.upstream_loader import load_functions
OUT=ROOT/"runs/middle_pilot";OUT.mkdir(parents=True,exist_ok=True)
doc=json.loads((ROOT/"data/open_papers/PMC6031728.json").read_text(encoding="utf-8"))
doc["text"]=doc["paragraphs"][0]+"\n\n"+doc["paragraphs"][-1]
doc["scope"]="Pilot uses original background and conclusion paragraphs; full abstract and XML retained separately"
source=(ROOT/"upstream/creat_graph_with_description.py").read_text(encoding="utf-8")
fixed=source.replace("        if not record or completion_delimiter in record:\n            continue","        record = record.replace(completion_delimiter, '').strip()\n        if not record:\n            continue",1)
fixed=fixed.replace("input_text=content[:3000]  # 限制输入长度","input_text=content  # caller must enforce a model token budget; no silent evidence loss",1)
working=ROOT/"working";working.mkdir(exist_ok=True)
(working/"creat_graph_with_description.py").write_text(fixed,encoding="utf-8")
(OUT/"minimal_parser.patch").write_text("".join(difflib.unified_diff(source.splitlines(True),fixed.splitlines(True),fromfile="upstream/creat_graph_with_description.py",tofile="working/creat_graph_with_description.py")),encoding="utf-8")
prompts=runpy.run_path(str(ROOT/"upstream/nano_graphrag/prompt.py"))["PROMPTS"]
client=AsyncOpenAI(api_key="local-only",base_url="http://127.0.0.1:8768/v1",timeout=180,max_retries=0)
cache={};calls=[]
async def complete(**kwargs):
    key=hashlib.sha256(kwargs["prompt"].encode()).hexdigest()
    if key in cache:return cache[key]
    saved=OUT/"model_calls.json"
    prior=json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else []
    if prior and prior[0].get("protocol_version")==2 and prior[0].get("prompt")==kwargs["prompt"]:
        old=prior[0]
        try:
            parsed=json.loads(old["response"])
            if "entities" in parsed and "relationships" in parsed:
                tuples=["("+"<|>".join(["entity",e["entity_name"],e["entity_type"],e["description"]])+")" for e in parsed["entities"]]
                tuples += ["("+"<|>".join(["relationship",r["src"],r["tgt"],r["description"],str(r["strength"])])+")" for r in parsed["relationships"]]
                protocol="##".join(tuples)+"##<|COMPLETE|>"
                old["protocol_adaptation"]="Saved REAL JSON response serialized to official tuple format; no new model generation"
                old["upstream_protocol_response"]=protocol
                calls.append(old);cache[key]=protocol
                saved.write_text(json.dumps(calls,ensure_ascii=False,indent=2),encoding="utf-8")
                return protocol
        except (ValueError,KeyError,TypeError):pass
    start=time.monotonic()
    schema={"type":"object","properties":{
      "entities":{"type":"array","minItems":2,"maxItems":6,"items":{"type":"object","properties":{
        "entity_name":{"type":"string"},"entity_type":{"type":"string","enum":types},"description":{"type":"string"}},
        "required":["entity_name","entity_type","description"],"additionalProperties":False}},
      "relationships":{"type":"array","minItems":1,"maxItems":6,"items":{"type":"object","properties":{
        "src":{"type":"string"},"tgt":{"type":"string"},"description":{"type":"string"},"strength":{"type":"integer","minimum":1,"maximum":10}},
        "required":["src","tgt","description","strength"],"additionalProperties":False}}},
      "required":["entities","relationships"],"additionalProperties":False}
    effective_prompt=kwargs["prompt"].split("######################",1)[0]+"\nSource text:\n"+doc["text"]
    response=await client.chat.completions.create(model="qwen-local",messages=[
      {"role":"system","content":"Extract entities and directed relationships from the source text. Use the requested JSON schema as the output protocol instead of tuple delimiters. Preserve negation. Use source-supported descriptions. Do not copy facts from examples. Relationship endpoints must be entity names in your entities array."},
      {"role":"user","content":effective_prompt}],
      response_format={"type":"json_schema","json_schema":{"name":"medical_graph","strict":True,"schema":schema}},
      temperature=0.1,max_tokens=1000,seed=42,extra_body={"repeat_penalty":1.15,"repeat_last_n":256})
    raw=response.choices[0].message.content or ""
    calls.append({"model":"Qwen2.5-1.5B-Instruct Q4_K_M","runtime":"local llama.cpp CPU",
      "system_prompt":kwargs.get("system_prompt"),"prompt":kwargs["prompt"],"effective_prompt":effective_prompt,"protocol_version":2,"adaptation":"Omit upstream unrelated few-shot examples for small local model; retain extraction instructions and original source","response":raw,
      "seconds":time.monotonic()-start,"usage":response.usage.model_dump() if response.usage else None,
      "finish_reason":response.choices[0].finish_reason,"generation_adaptation":"repeat_penalty=1.15; temperature=0.1","synthetic_response":False})
    parsed=json.loads(raw)
    tuples=[]
    for entity in parsed["entities"]:
        tuples.append("("+"<|>".join(["entity",entity["entity_name"],entity["entity_type"],entity["description"]])+")")
    for rel in parsed["relationships"]:
        tuples.append("("+"<|>".join(["relationship",rel["src"],rel["tgt"],rel["description"],str(rel["strength"])])+")")
    protocol_response="##".join(tuples)+"##<|COMPLETE|>"
    calls[-1]["protocol_adaptation"]="Schema-constrained real JSON serialized into upstream tuple format"
    calls[-1]["upstream_protocol_response"]=protocol_response
    cache[key]=protocol_response
    (OUT/"model_calls.json").write_text(json.dumps(calls,ensure_ascii=False,indent=2),encoding="utf-8")
    return protocol_response
dependencies={"List":List,"re":re,"PROMPTS":prompts,"openai_complete_if_cache":complete}
names=["clean_str","extract_entities_with_description"]
# Public semantic-type names only; licensed concept data is not substituted.
types=["Disease or Syndrome","Therapeutic or Preventive Procedure","Clinical Attribute","Finding","Physiologic Function"]
async def main():
    updated,provenance=load_functions("creat_graph_with_description.py",names,dependencies,"working")
    entities,relations=await updated["extract_entities_with_description"](doc["text"],types)
    allowed=[e["entity_name"] for e in entities]
    if any(r["src"] not in allowed or r["tgt"] not in allowed for r in relations):
        start=time.monotonic()
        schema={"type":"object","properties":{"relationships":{"type":"array","maxItems":6,"items":{
          "type":"object","properties":{"src":{"type":"string","enum":allowed},"tgt":{"type":"string","enum":allowed},
          "description":{"type":"string"},"strength":{"type":"integer","minimum":1,"maximum":10}},
          "required":["src","tgt","description","strength"],"additionalProperties":False}}},
          "required":["relationships"],"additionalProperties":False}
        task="Identify only directed relationships supported by the original source between the provided entities. Use the exact entity names as endpoints. Preserve negation and comparisons. Return an empty list if no supported relationship exists.\\nSOURCE:\\n"+doc["text"]+"\\nENTITIES:\\n"+json.dumps(entities)
        response=await client.chat.completions.create(model="qwen-local",messages=[{"role":"user","content":task}],
          response_format={"type":"json_schema","json_schema":{"name":"entity_relationships","strict":True,"schema":schema}},
          temperature=0,max_tokens=400,seed=42)
        raw=response.choices[0].message.content or ""
        repaired=json.loads(raw)["relationships"]
        followup={"model":"Qwen2.5-1.5B-Instruct Q4_K_M","prompt":task,"response":raw,"seconds":time.monotonic()-start,
          "finish_reason":response.choices[0].finish_reason,"synthetic_response":False,
          "reason":"Initial model supplied endpoints absent from entity list; real model call constrained to actual extracted names; no hand-written edges"}
        (OUT/"relationship_repair.json").write_text(json.dumps(followup,ensure_ascii=False,indent=2),encoding="utf-8")
        tuples=["("+"<|>".join(["entity",e["entity_name"],e["entity_type"],e["description"]])+")" for e in entities]
        tuples+=["("+"<|>".join(["relationship",r["src"],r["tgt"],r["description"],str(r["strength"])])+")" for r in repaired]
        protocol="##".join(tuples)+"##<|COMPLETE|>"
        for key in list(cache):cache[key]=protocol
        entities,relations=await updated["extract_entities_with_description"](doc["text"],types)
        if any(r["src"] not in allowed or r["tgt"] not in allowed for r in relations):raise ValueError("Relationship endpoint validation failed")
        calls.append(followup)
    original,_=load_functions("creat_graph_with_description.py",names,dependencies)
    old_entities,old_relations=await original["extract_entities_with_description"](doc["text"],types)
    data={"stage":"middle-layer abstract extraction only","document":doc,"source_binding":provenance,
      "model_calls":len(calls),"synthetic_response":False,
      "entities":entities,"relationships":relations,
      "same_real_response_original_parser":{"entities":len(old_entities),"relationships":len(old_relations)},
      "not_completed":["UMLS bottom layer","reference-informed user graph relations","three-layer linking","full paper evaluation"]}
    (OUT/"extraction.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"entities":len(entities),"relationships":len(relations),"real_model_calls":len(calls),"original_parser_entities":len(old_entities),"original_parser_relationships":len(old_relations),"out":str(OUT)},ensure_ascii=False),flush=True)
    if not entities or not relations:raise RuntimeError("Extraction failed; inspect real raw response, do not substitute fixtures.")
asyncio.run(main())
