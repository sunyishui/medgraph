import copy,json,re
from common import L,load,save,call,tre
data=json.loads((L/"results/fair_budget_contexts.json").read_text(encoding="utf-8"))
context=json.loads(data["contexts"]["single_path"]["context"])
allowed=sorted({n["source_id"] for n in context["nodes"]})
tags=load("runs/multidoc_mesh/tag_tree.json");parent=tags["nodes"][tags["roots"][0]]["tags"]
rows=[]
for code,enforce in [("C0_single_free_ids",False),("C2_single_bound_ids",True)]:
 previous=json.loads((L/"model_calls"/(code+".json")).read_text(encoding="utf-8"))
 if not previous.get("completed"):continue
 initial=json.loads(previous["output"])
 req=copy.deepcopy(previous["request"]);schema=req["response_format"]["json_schema"]["schema"]
 user="QUESTION: "+data["question"]+"\nLAST RESPONSE: "+json.dumps(initial,ensure_ascii=False)+"\nSUMMARY: "+json.dumps(parent,ensure_ascii=False)+"\nALLOWED SOURCE IDS: "+json.dumps(allowed)
 system="Refine the previous answer using the parent summary. Preserve uncertainty and correct source identifiers. Return the same JSON claims format, using only allowed source IDs. Do not invent evidence."
 name=code+"_refined"
 rec=call(name,system,user,schema=schema,max_tokens=650)
 row={"condition":name,"enforced_source_ids":enforce,"seconds":rec["seconds"],"finish_reason":rec.get("finish_reason")}
 if rec.get("completed"):
  try:
   obj=json.loads(rec["output"]);claims=obj["claims"];ids=[s for c in claims for s in c["source_ids"]]
   row.update(valid_source_identifier_ratio=sum(s in allowed for s in ids)/len(ids) if ids else None,
      invalid_ids=[s for s in ids if s not in allowed],claim_count=len(claims))
   (L/"results"/(name+"_answer.txt")).write_text("\n\n".join(c["text"]+" ["+", ".join(c["source_ids"])+"]" for c in claims),encoding="utf-8")
  except (KeyError,ValueError) as exc:row["error"]=str(exc)
 rows.append(row)
save("results/source_refinement_experiment.json",{"rows":rows,"parent_summary":parent,
 "note":"Identifier validity after upward refinement only; actual citation entailment unverified"})
print(json.dumps(rows,ensure_ascii=False,indent=2))
