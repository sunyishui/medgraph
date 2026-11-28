"""Convert an explicitly selected licensed subset JSON to method-entry bottom graphs."""
import argparse,json,os,pathlib,sys
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.umls_graph import subset_to_graph
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--subset",type=pathlib.Path,required=True)
 ap.add_argument("--output",type=pathlib.Path,required=True)
 a=ap.parse_args()
 if a.output.exists():raise ValueError("Choose new output path")
 subset=json.loads(a.subset.read_text(encoding="utf-8"))
 os.environ["HF_HOME"]=str(P/"cache/huggingface");os.environ["HF_HUB_OFFLINE"]="1"
 from fastembed import TextEmbedding
 m=TextEmbedding("BAAI/bge-small-en-v1.5",cache_dir=str(P/"cache/fastembed"),threads=2)
 graph=subset_to_graph(subset,embed=lambda s:next(iter(m.embed([s]))).tolist(),
    embedding_model="BAAI/bge-small-en-v1.5")
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open("x",encoding="utf-8") as f:json.dump([graph],f,ensure_ascii=False,indent=2)
 print(json.dumps({"nodes":len(graph["nodes"]),"edges":len(graph["edges"]),"status":"unreviewed"}))
if __name__=="__main__":main()
