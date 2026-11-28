"""Write only an explicitly reviewed real model subset, preserving quotes/predicate."""
import argparse,hashlib,json,os,pathlib,sys
from typing import List,Dict
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from neo4j import GraphDatabase
from fastembed import TextEmbedding
from repro.upstream_loader import load_functions
from repro.prepare_working import prepare_working_copy
from repro.evidence import locate_quote
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--run-dir",type=pathlib.Path,default=P/"runs/extraction_3b");a=ap.parse_args()
    out=a.run_dir
    data_path=out/"extraction.json";data=json.loads(data_path.read_text(encoding="utf-8"))
    review=json.loads((out/"semantic_review.json").read_text(encoding="utf-8"))
    if review["input_sha256"]!=hashlib.sha256(data_path.read_bytes()).hexdigest():raise ValueError("Review no longer matches extraction")
    if review["status"]!="approved_subset_for_learning_pilot":raise ValueError("No approved real subset")
    selected_e=review["approved_entity_indices"];selected_r=review["approved_relationship_indices"]
    es=[data["entities"][i] for i in selected_e];rs=[data["relationships"][i] for i in selected_r]
    names={e["name"] for e in es}
    if not es or not rs:raise ValueError("Empty approved graph")
    source=data["source_document"]["text"]
    for r in rs:
        if r["source"] not in names or r["target"] not in names or locate_quote(source,r["evidence_quote"]) is None:
            raise ValueError("Broken approved relationship")
    os.environ["HF_HOME"]=str(P/"cache/huggingface");os.environ["HF_HUB_DISABLE_XET"]="1"
    emb=TextEmbedding("BAAI/bge-small-en-v1.5",cache_dir=str(P/"cache/fastembed"),threads=2)
    cache={}
    def vector(text):
        if text not in cache:cache[text]=next(iter(emb.embed([text]))).tolist()
        return cache[text]
    cfg=json.loads((P/".local_config.json").read_text(encoding="utf-8"))
    class Graph:
        def __init__(self):
            self.driver=GraphDatabase.driver(cfg["neo4j_uri"],auth=(cfg["neo4j_user"],cfg["neo4j_password"]),connection_timeout=10)
            self.driver.verify_connectivity()
        def query(self,q,params=None):
            with self.driver.session() as s:return [r.data() for r in s.run(q,params or {})]
    graph=Graph();prepare_working_copy(out/"upstream_changes.patch")
    ns,binding=load_functions("creat_graph_with_description.py",["create_neo4j_nodes_and_relationships"],
        {"List":List,"Dict":Dict,"get_embedding":vector},"working")
    entities=[{"entity_name":e["name"].upper(),"entity_type":e["type"].upper(),"description":e["context"]} for e in es]
    relations=[{"src":r["source"].upper(),"tgt":r["target"].upper(),"description":r["description"],"strength":str(r["strength"])} for r in rs]
    signature=hashlib.sha256(data_path.read_bytes()).hexdigest()[:12]
    gid="middle-PMC6031728-3b-"+signature
    ns["create_neo4j_nodes_and_relationships"](graph,entities,relations,gid)
    doc=data["source_document"]
    graph.query("""MERGE (d:SourceDocument {id:$doi}) SET d.title=$title,d.url=$url,d.text=$text
        WITH d MATCH (n) WHERE n.gid=$gid
        SET n.layer='middle',n.source_document_id=$doi,n.review_status='learning_pilot_subset'
        MERGE (d)-[:MENTIONS]->(n)""",{"doi":doc["doi"],"title":doc["title"],"url":doc["source_url"],"text":source,"gid":gid})
    for r in rs:
        graph.query("""MATCH (a)-[edge]->(b) WHERE a.gid=$gid AND b.gid=$gid AND a.id=$src AND b.id=$tgt
          SET edge.predicate=$predicate,edge.source_quote=$quote,edge.source_document_id=$doi,
              edge.review_status='assistant_source_checked_subset'
          RETURN count(edge) AS updated""",{"gid":gid,"src":r["source"].upper(),"tgt":r["target"].upper(),
          "predicate":r["predicate"],"quote":r["evidence_quote"],"doi":doc["doi"]})
    nodes=graph.query("MATCH (n) WHERE n.gid=$gid RETURN n.id AS name,labels(n) AS types,n.description AS context,n.source_document_id AS source_id",{"gid":gid})
    edges=graph.query("""MATCH (a)-[r]->(b) WHERE a.gid=$gid AND b.gid=$gid
        RETURN a.id AS source,type(r) AS storage_type,b.id AS target,r.predicate AS predicate,r.description AS description,r.source_quote AS evidence_quote""",{"gid":gid})
    graph.driver.close()
    if len(nodes)!=len(entities) or len(edges)!=len(relations):raise RuntimeError("Readback count differs; inspect database")
    report={"stage":"Actual reviewed middle-layer subset only","gid":gid,"source_document":doc["doi"],"model":data["source_binding_model"],
      "nodes":nodes,"edges":edges,"source_binding":binding,"review_scope":review["limitations"],
      "not_completed":["Whole-document coverage","Independent expert validation","UMLS bottom graph","Three-layer linking and full U-Retrieval"]}
    (out/"graph.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"nodes":len(nodes),"edges":len(edges),"gid":gid,"status":"reviewed_learning_subset_not_full_reproduction"},ensure_ascii=False))
if __name__=="__main__":main()

