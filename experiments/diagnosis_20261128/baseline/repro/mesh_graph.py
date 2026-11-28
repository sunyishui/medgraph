"""Build a real MeSH RDF terminology subgraph; no UMLS data or inferred clinical predicates."""
from datetime import datetime,timezone
def mesh_to_graph(records,*,embed,embedding_model):
 if not records:raise ValueError("No real MeSH records")
 ids={r["id"] for r in records}
 if len(ids)!=len(records):raise ValueError("Duplicate descriptor ID")
 nodes=[];edges=[]
 for r in records:
  if not r["id"].startswith("D") or not r.get("uri") or not r.get("name"):raise ValueError("Incomplete MeSH descriptor")
  context=r.get("scope_note","")
  node={"id":r["id"],"name":r["name"],"types":["MESH_DESCRIPTOR"],"context":context,
    "source_id":r["uri"],"source_url":r["uri"].replace("http:","https:"),
    "taxonomy":"MeSH","raw_descriptor":r["descriptor"],"raw_concept":r["concept"]}
  node["embedding"]=embed(f'name: {r["name"]}; type: MESH_DESCRIPTOR; context: {context}')
  nodes.append(node)
  parents=r["broader"] if isinstance(r["broader"],list) else [r["broader"]]
  for uri in parents:
   target=uri.rsplit("/",1)[-1]
   if target in ids:
    edges.append({"source":r["id"],"target":target,"type":"HAS_BROADER_TERM",
      "description":"MeSH broaderDescriptor hierarchy; not a treatment or causal assertion",
      "source_id":r["uri"],"rdf_predicate":"http://id.nlm.nih.gov/mesh/vocab#broaderDescriptor"})
 return {"graph_id":"mesh:public-rdf-subset","layer":"bottom","taxonomy":"MeSH",
   "review_status":"unreviewed","embedding_model":embedding_model,"nodes":nodes,"edges":edges,
   "scope":"Public MeSH descriptors, preferred-concept scope notes and explicit broaderDescriptor edges",
   "retrieved_utc":datetime.now(timezone.utc).isoformat(),
   "method_change":"MeSH replaces UMLS; UMLS semantic-type equality cannot be applied to MeSH descriptor class"}
