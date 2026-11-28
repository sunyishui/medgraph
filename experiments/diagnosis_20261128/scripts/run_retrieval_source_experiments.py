import copy,csv,json,re,time
from common import L,load,save,call,tre,exercise
data=json.loads((L/"results/fair_budget_contexts.json").read_text(encoding="utf-8"))
question=data["question"];contexts=data["contexts"]
def schema(allowed,enforce):
 id_schema={"type":"string","enum":allowed} if enforce else {"type":"string","minLength":1,"maxLength":110}
 item={"type":"object","properties":{"text":{"type":"string","minLength":1,"maxLength":250},
  "source_ids":{"type":"array","items":id_schema,"minItems":1,"maxItems":2}},
  "required":["text","source_ids"],"additionalProperties":False}
 return {"type":"object","properties":{"claims":{"type":"array","items":item,"minItems":1,"maxItems":4}},
    "required":["claims"],"additionalProperties":False}
system="Answer the question using only supplied node descriptions. Distinguish what was studied from what was effective. Return JSON claims, each with text and source_ids. Cite only source_id values actually present in the context. Do not invent identifiers or facts."
rows=[];records={}
for name,mode,enforce in [("C0_single_free_ids","single_path",False),("C1_dual_free_ids","dual_path",False),
                          ("C2_single_bound_ids","single_path",True),("C3_dual_bound_ids","dual_path",True)]:
 context=contexts[mode]["context"];obj=json.loads(context);allowed=sorted({n["source_id"] for n in obj["nodes"]})
 user="QUESTION: "+question+"\nALLOWED SOURCE IDS: "+json.dumps(allowed)+"\nCONTEXT: "+context
 rec=call(name,system,user,schema=schema(allowed,enforce),max_tokens=650)
 records[name]=rec
 row={"condition":name,"retrieval_policy":mode,"source_enum_constraint":enforce,
 "context_budget_tokens":contexts[mode]["context_budget_tokens"],"actual_context_tokens_estimate":contexts[mode]["tokens"],
 "new_model_seconds":rec["seconds"],"finish_reason":rec.get("finish_reason"),"completed":rec.get("completed",False)}
 if rec.get("completed"):
  try:
   answer=json.loads(rec["output"]);claims=answer["claims"];text="\n".join(c["text"] for c in claims)
   citations=[s for c in claims for s in c["source_ids"]];valid=[s for s in citations if s in allowed]
   probes={"DASH":bool(re.search(r"\bDASH\b|dietary approaches to stop hypertension",text,re.I)),
    "home_exercise":exercise(text),"TRE":tre(text)}
   row.update(probes,probe_coverage=sum(probes.values())/3,valid_source_identifier_ratio=len(valid)/len(citations) if citations else None,
      invalid_source_ids=[s for s in citations if s not in allowed],claims=len(claims),
      medical_entailment_verified=False,all_expected_graph_interventions_covered=probes["DASH"] and probes["TRE"])
   rendered="\n\n".join(c["text"]+" ["+", ".join(c["source_ids"])+"]" for c in claims)
   (L/"results"/(name+"_answer.txt")).write_text(rendered,encoding="utf-8")
  except (KeyError,ValueError,TypeError) as exc:row["parse_error"]=str(exc)
 rows.append(row);save("results/live_retrieval_source_experiments.json",{"rows":rows,
  "note":"Two upper graphs only: all-upper arm is same as dual; shared context renderer/budget and fixed model/seed. Identifier validity is not evidence entailment."})
with (L/"results/live_retrieval_source_experiments.csv").open("w",encoding="utf-8-sig",newline="") as f:
 keys=sorted(set().union(*(r.keys() for r in rows)));w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
print(json.dumps(rows,ensure_ascii=False,indent=2),flush=True)
