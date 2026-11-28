"""Assemble reviewed subgraphs without inventing entities or approving reference support."""
import copy,json
from repro.cross_layer import reference_candidates
from repro.retrieval_pipeline import validate_graph

def scoped_id(gid,local_id):
    return json.dumps([gid,local_id],ensure_ascii=False,separators=(",",":"))

def assemble_three_layers(subgraphs,*,threshold=0.6,max_nodes=10000,allow_unreviewed=False):
    """All lower graphs form a catalog; each top graph has its own retrieval view.
    Ranking starts ONLY in the selected top graph. Lower-layer context enters by
    explicit graph expansion, never by global ranking. This scoping policy is a
    supplementary implementation choice, not a claimed recovered author pipeline.
    """
    if max_nodes<1:raise ValueError("Positive node budget required")
    if not subgraphs:raise ValueError("No subgraphs")
    gids=set();layers=set();nodes=[];edges=[];top={}
    embedding_models=set()
    for g in subgraphs:
        validate_graph(g,allow_unreviewed=allow_unreviewed)
        gid=g["graph_id"];layer=g["layer"]
        if not isinstance(gid,str) or not gid or gid in gids:raise ValueError("Duplicate/empty graph ID")
        if layer not in {"top","middle","bottom"}:raise ValueError("Invalid layer")
        if not g.get("embedding_model"):raise ValueError("Embedding model identity required")
        embedding_models.add(g["embedding_model"]);gids.add(gid);layers.add(layer)
        if layer=="top":top[gid]=[]
        for original in g["nodes"]:
            n=copy.deepcopy(original)
            if not isinstance(n["id"],str) or not n["id"]:raise ValueError("Nonempty string node ID required")
            n["local_id"]=n["id"];n["id"]=scoped_id(gid,n["local_id"])
            n["graph_id"]=gid;n["layer"]=layer
            nodes.append(n)
            if layer=="top":top[gid].append(n["id"])
        for original in g["edges"]:
            e=copy.deepcopy(original)
            e["source"]=scoped_id(gid,e["source"]);e["target"]=scoped_id(gid,e["target"])
            e["graph_id"]=gid;e["kind"]="within_layer";edges.append(e)
    if layers!={"top","middle","bottom"}:raise ValueError("All three real input layers required")
    if len(embedding_models)!=1:raise ValueError("Mixed embedding models")
    if len(nodes)>max_nodes:raise ValueError("Node budget exceeded; choose a smaller explicit input subset")
    references=reference_candidates(nodes,threshold=threshold)
    for e in references["links"]:e["kind"]="cross_layer_candidate"
    views={}
    lower={n["id"] for n in nodes if n["layer"]!="top"}
    for gid,seeds in top.items():
        allowed=lower|set(seeds)
        views[gid]={"review_status":"unreviewed" if any(g.get("review_status")!="approved" for g in subgraphs) else "approved","graph_id":gid,
           "nodes":[copy.deepcopy(n) for n in nodes if n["id"] in allowed],
           "edges":[copy.deepcopy(e) for e in edges+references["links"]
                    if e["source"] in allowed and e["target"] in allowed],
           "seed_node_ids":list(seeds),
           "reference_status":"similarity_candidates_not_semantically_verified",
           "embedding_model":next(iter(embedding_models))}
    return {"graphs":views,"reference_rule":references["rule"],
      "counts":{"subgraphs":len(subgraphs),"nodes":len(nodes),"within_layer_edges":len(edges),
                "reference_candidates":len(references["links"])},
      "scope":"Structural assembly only; reviewed source graphs do not establish reference entailment",
      "interpretation":"Top-only ranking; lower catalog accessible by explicit expansion",
      "not_completed":["reference-enhanced relationship generation","semantic reference validation","live evaluation"]}
