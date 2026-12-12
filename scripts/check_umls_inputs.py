"""Read-only UMLS RRF shape checks. Never downloads or substitutes licensed data."""
import argparse,json,pathlib,sys
REQUIRED={"MRCONSO.RRF":18,"MRDEF.RRF":8,"MRSTY.RRF":6,"MRREL.RRF":16}
def inspect(root):
    result={"status":"missing_inputs","scope":"Presence and first 100 nonblank rows only; does not verify authorization or full dataset","files":{}}
    for name,fields in REQUIRED.items():
        candidates=sorted(root.rglob(name)) if root.exists() else []
        item={"required":name!="MRDEF.RRF","found":len(candidates),"expected_columns":fields,"sampled_rows":0,"malformed_rows":[]}
        if len(candidates)==1:
            path=candidates[0]
            item["bytes"]=path.stat().st_size
            with path.open(encoding="utf-8-sig",errors="strict") as handle:
                for line_number,line in enumerate(handle,1):
                    if not line.strip():continue
                    columns=line.rstrip("\r\n").split("|")
                    if columns[-1]=="":columns.pop()
                    item["sampled_rows"]+=1
                    if len(columns)!=fields:item["malformed_rows"].append(line_number)
                    if item["sampled_rows"]>=100:break
            item["usable_sample"]=item["sampled_rows"]>0 and not item["malformed_rows"]
        result["files"][name]=item
    if all(x.get("usable_sample",False) for x in result["files"].values() if x["required"]):
        result["status"]="sample_shapes_ok"
    return result
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--data-dir",type=pathlib.Path,required=True)
    parser.add_argument("--output",type=pathlib.Path)
    args=parser.parse_args()
    report=inspect(args.data_dir)
    data=json.dumps(report,ensure_ascii=False,indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(data,encoding="utf-8")
    print(data)
    sys.exit(0 if report["status"]=="sample_shapes_ok" else 2)

