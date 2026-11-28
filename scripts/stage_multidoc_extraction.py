import json,pathlib,sys,time
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.bounded_local_backend import BoundedLocalBackend
O=P/"runs/multidoc_mesh";O.mkdir(exist_ok=True)
events=[]
def emit(stage,data):
 events.append({"stage":stage,"data":data})
 (O/"preparation_events.json").write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding="utf-8")
 print(stage, data.get("finish_reason",""),flush=True)
backend=BoundedLocalBackend(P,emit,O/"model_cache")
docs=[]
for layer in ["middle","top"]:
 for d in json.loads((P/f"data/multidoc_mesh/{layer}_documents.json").read_text(encoding="utf-8")):
  print("DOCUMENT",layer,d["id"],flush=True)
  result=backend.chunker().run(d["id"],d["text"])
  records=[]
  for chunk in result["chunks"]:
   print("EXTRACT",d["id"],flush=True)
   extraction=backend.extract(chunk["text"])
   records.append({"chunk":chunk,"extraction":extraction})
   (O/(d["id"]+"_extraction.json")).write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
  docs.append({"id":d["id"],"layer":layer,"chunks":result,"records":records})
  (O/"prepared_documents.json").write_text(json.dumps(docs,ensure_ascii=False,indent=2),encoding="utf-8")
print("DOCUMENT EXTRACTION COMPLETE",len(docs),flush=True)
