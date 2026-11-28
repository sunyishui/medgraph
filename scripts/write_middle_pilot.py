import difflib,json,os,pathlib,re,sys
from typing import List,Dict
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
os.environ["HF_HOME"]=str(P/"cache/huggingface");os.environ["HF_HUB_DISABLE_XET"]="1"
from neo4j import GraphDatabase
from fastembed import TextEmbedding
from repro.upstream_loader import load_functions
O=P/"runs/middle_pilot"
data=json.loads((O/"extraction.json").read_text(encoding="utf-8"))
cfg=json.loads((P/".local_config.json").read_text(encoding="utf-8"))
if not data["entities"] or not data["relationships"]:raise ValueError("No actual extracted graph to write")
from repro.quality import audit_graph
candidate={"nodes":[{"name":e["entity_name"]} for e in data["entities"]],
 "edges":[{"source":r["src"],"target":r["tgt"],"context":r["description"]} for r in data["relationships"]]}
check=audit_graph(candidate)
(O/"prewrite_quality_audit.json").write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding="utf-8")
if check["status"]=="failed":raise RuntimeError("Model graph rejected before writing; inspect prewrite_quality_audit.json")
model=TextEmbedding("BAAI/bge-small-en-v1.5",cache_dir=str(P/"cache/fastembed"),threads=2)
cache={}
def embedding(text):
    if text not in cache:cache[text]=next(iter(model.embed([text]))).tolist()
    return cache[text]
class Graph:
    def __init__(self):
        self.driver=GraphDatabase.driver(cfg["neo4j_uri"],auth=(cfg["neo4j_user"],cfg["neo4j_password"]),connection_timeout=10)
        self.driver.verify_connectivity()
    def query(self,query,params=None):
        with self.driver.session() as session:return [r.data() for r in session.run(query,params or {})]
graph=Graph()
# Keep official node/relationship write function; make entity vector content match paper name/type/context.
file=P/"working/creat_graph_with_description.py"
source=file.read_text(encoding="utf-8")
source=source.replace('embedding_text = f"{entity_name}: {description}" if description else entity_name','embedding_text = f"name: {entity_name}; type: {entity_type}; context: {description}"',1)
file.write_text(source,encoding="utf-8")
original=(P/"upstream/creat_graph_with_description.py").read_text(encoding="utf-8")
(O/"minimal_parser.patch").write_text("".join(difflib.unified_diff(original.splitlines(True),source.splitlines(True),fromfile="upstream/creat_graph_with_description.py",tofile="working/creat_graph_with_description.py")),encoding="utf-8")
ns,binding=load_functions("creat_graph_with_description.py",["create_neo4j_nodes_and_relationships"],{"List":List,"Dict":Dict,"get_embedding":embedding},"working")
gid="middle-PMC6031728-abstract-pilot-v1"
ns["create_neo4j_nodes_and_relationships"](graph,data["entities"],data["relationships"],gid)
doc=data["document"]
graph.query("""MERGE (d:SourceDocument {id:$id})
SET d.title=$title,d.doi=$doi,d.url=$url,d.text=$text,d.license=$license
WITH d MATCH (n) WHERE n.gid=$gid
SET n.layer='middle',n.source_document_id=$id
MERGE (d)-[:MENTIONS]->(n)""",{"id":doc["doi"],"title":doc["title"],"doi":doc["doi"],"url":doc["source_url"],"text":doc["text"],"license":"\n".join(doc["license_text"]),"gid":gid})
nodes=graph.query("MATCH (n) WHERE n.gid=$gid RETURN n.id AS name,labels(n) AS types,n.description AS context,n.source_document_id AS source_id",{"gid":gid})
edges=graph.query("MATCH (a)-[r]->(b) WHERE a.gid=$gid AND b.gid=$gid RETURN a.id AS source,type(r) AS type,b.id AS target,r.description AS context",{"gid":gid})
plugin=graph.query("RETURN apoc.version() AS apoc,gds.version() AS gds")
result={"stage":"Actual middle-layer write/readback; not three-layer reproduction","gid":gid,"model":"Qwen2.5-1.5B-Instruct Q4_K_M","embedding":"BAAI/bge-small-en-v1.5 local CPU 384 dimensions","source_binding":binding,"nodes":nodes,"edges":edges,"plugins":plugin,"umls_used":False,"source_document":doc["doi"]}
(O/"graph.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
graph.driver.close()
if not nodes or not edges:raise RuntimeError("Database graph empty or has no relationships")
print(json.dumps({"nodes":len(nodes),"edges":len(edges),"source_document":doc["doi"],"plugins":plugin},ensure_ascii=False),flush=True)

