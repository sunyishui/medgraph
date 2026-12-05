"""Replay source loss, or rerun ONLY answer/refinement on frozen original evidence."""
import argparse,json,pathlib,sys,traceback
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from scripts.replay_source_chain import run
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output",required=True);parser.add_argument("--live",action="store_true")
    args=parser.parse_args();out=pathlib.Path(args.output);out.mkdir(parents=True,exist_ok=False)
    def read(path):return json.loads((P/path).read_text(encoding="utf-8"))
    def save(name,data):(out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    events=[]
    def emit(stage,data):
        events.append({"stage":stage,"data":data});save("events.json",events)
    try:
        chain=read("experiments/diagnosis_20261128/traces/source_identifier_chain.json")
        if not args.live:
            result=run(chain);save("result.json",result);return 0
        from repro.bounded_local_backend import BoundedLocalBackend
        backend=BoundedLocalBackend(P,emit,out/"model_cache")
        saved=read("runs/multidoc_mesh/answer_result.json");tree=read("runs/multidoc_mesh/tag_tree.json")
        original=next(r for r in chain if r["event_index"]==45)
        question=original["input"].split("\nLAST RESPONSE: ",1)[0].removeprefix("QUESTION: ")
        initial=backend.answer(question,json.dumps(saved["context"],ensure_ascii=False));response=initial;steps=[]
        for item in reversed(saved["route"]["path"][:-1]):
            node=tree["nodes"][item["node_id"]]
            prompt="QUESTION: "+question+"\nLAST RESPONSE: "+response+"\nSUMMARY: "+str(node["tags"])+"\nAdjust the response using the updated information. Preserve source identifiers. Do not invent facts."
            response=backend.refine(prompt);steps.append({"node_id":node["id"],"response":response})
        save("result.json",{"mode":"live_frozen_evidence","initial":initial,"refinement_steps":steps,
            "response":response,"claims":backend._source_answer.last_claims,"semantic_support":"not_verified"})
        return 0
    except Exception as exc:
        save("result.json",{"status":"failed","error":str(exc),"traceback":traceback.format_exc()});return 1
if __name__=="__main__":raise SystemExit(main())
