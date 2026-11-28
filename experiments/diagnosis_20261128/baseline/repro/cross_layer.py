"""Supplement: repository ref_link matching rule, not semantic entailment."""
import math
from repro.tag_tree import cosine

def reference_candidates(nodes, *, threshold=0.6):
    """Return directed top->middle and middle->bottom candidates, preserving IDs."""
    by_id={}
    for n in nodes:
        if n["id"] in by_id:raise ValueError("Node IDs must be globally unique")
        if n["layer"] not in {"top","middle","bottom"}:raise ValueError("Unknown layer")
        v=n["embedding"]
        if not v or not all(math.isfinite(float(x)) for x in v):raise ValueError("Invalid embedding")
        if not n.get("source_id") or not n.get("types"):raise ValueError("Missing provenance or type")
        by_id[n["id"]]=n
    if not -1<=threshold<=1:raise ValueError("Invalid similarity threshold")
    dims={len(n["embedding"]) for n in nodes}
    if len(dims)>1:raise ValueError("Mixed embedding dimensions")
    links=[]
    for upper,lower in [("top","middle"),("middle","bottom")]:
        for a in nodes:
            if a["layer"]!=upper:continue
            for b in nodes:
                if b["layer"]!=lower:continue
                mesh_bottom=lower=="bottom" and b.get("taxonomy")=="MeSH"
                if not mesh_bottom and set(a["types"])!=set(b["types"]):continue
                score=cosine(a["embedding"],b["embedding"])
                if score>threshold:
                    links.append({"source":a["id"],"target":b["id"],"type":"DEFINITION" if mesh_bottom else "REFERENCE",
                        "similarity":score,"source_id":a["source_id"],"reference_source_id":b["source_id"],
                        "semantic_support":"not_established","matching_policy":"MeSH descriptor semantic matching without UMLS type equality" if mesh_bottom else "same-type semantic matching"})
    return {"links":links,"rule":{"types":"equal sets except MeSH bottom descriptors (no UMLS semantic classes)","similarity":"strictly greater than threshold",
            "threshold":threshold,"direction":"top->middle->bottom","basis":"upstream/utils.py:ref_link"},
            "status":"candidates_only_not_semantically_verified"}
