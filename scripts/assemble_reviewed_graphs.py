"""Assemble externally prepared, reviewed real graph JSON. No LLM or database calls."""
import argparse,json,pathlib,sys
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.graph_assembly import assemble_three_layers
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--input",required=True,type=pathlib.Path,help="JSON array of reviewed subgraphs")
 ap.add_argument("--output",required=True,type=pathlib.Path)
 ap.add_argument("--threshold",type=float,default=.6)
 ap.add_argument("--max-nodes",type=int,default=10000)
 a=ap.parse_args()
 data=json.loads(a.input.read_text(encoding="utf-8"))
 if not isinstance(data,list):raise ValueError("Input must be a JSON array of subgraphs")
 result=assemble_three_layers(data,threshold=a.threshold,max_nodes=a.max_nodes)
 if a.output.resolve()==a.input.resolve():raise ValueError("Cannot overwrite input")
 # Output directory must already exist: caller chooses it explicitly.
 with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
 print(json.dumps({"status":"structurally_assembled","counts":result["counts"],
    "reference_support":"not_established","full_reproduction":False}))
if __name__=="__main__":main()
