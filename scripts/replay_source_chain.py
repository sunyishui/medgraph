"""Read original saved records; report transport failure, not semantic accuracy."""
import json,pathlib,re,sys
P=pathlib.Path(__file__).resolve().parents[1]
def run(records):
    allowed=set();result=[]
    for record in records:
        stage=record["event_index"];output=record["output"]
        if "GRAPH PART: " in record["input"]:
            graph=json.loads(record["input"].split("GRAPH PART: ",1)[1])
            from repro.source_bound_answer import source_ids_in
            present=source_ids_in(graph);allowed.update(present)
            carried=sorted(s for s in present if s in output)
            result.append({"event_index":stage,"input_source_count":len(present),
                "output_source_ids":carried,"source_transport":"lost" if present and not carried else "inspect"})
        else:
            ids=re.findall(r"\bsource[_ ]?id\s*:\s*([^\s,)]+)",output,flags=re.I)
            result.append({"event_index":stage,"output_source_ids":ids,
                "invalid_source_ids":sorted(set(ids)-allowed)})
    return {"mode":"replay_original_real_records","new_model_calls":0,"stages":result,
            "semantic_support":"not_evaluated"}
if __name__=="__main__":
    sys.path.insert(0,str(P))
    records=json.loads((P/"experiments/diagnosis_20261128/traces/source_identifier_chain.json").read_text(encoding="utf-8"))
    report=run(records);out=pathlib.Path(sys.argv[1])
    with out.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
