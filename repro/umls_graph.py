"""Licensed UMLS subset -> concept graph. Raw source relation codes remain raw."""
DIRECTION_SOURCE="https://www.nlm.nih.gov/research/umls/implementation_resources/query_diagrams/er1.html"
def subset_to_graph(subset,*,embed,embedding_model):
    if subset.get("status")!="subset_prepared" or subset.get("missing_requested_cuis"):
        raise ValueError("Require complete explicitly selected UMLS subset")
    release=subset["release"]
    if not release or not subset["concepts"]:raise ValueError("Empty UMLS release/subset")
    source_id="UMLS:"+release
    nodes=[];ids=set()
    for c in subset["concepts"]:
        cui=c["cui"]
        if cui in ids:raise ValueError("Duplicate CUI")
        ids.add(cui)
        if not c["names"] or not c["semantic_types"]:raise ValueError("Term lacks name or semantic type")
        ranked=sorted(c["names"],key=lambda n:(not n["is_preferred"],n["source"],n["name"]))
        name=ranked[0]["name"]
        context="; ".join(dict.fromkeys(x["text"] for x in c["definitions"]))
        types=sorted({x["name"].upper() for x in c["semantic_types"]})
        n={"id":cui,"name":name,"types":types,"context":context,"source_id":source_id,
            "cui":cui,"names":c["names"],"definitions":c["definitions"],"semantic_types":c["semantic_types"]}
        n["embedding"]=embed(f'name: {name}; type: {", ".join(types)}; context: {context}')
        nodes.append(n)
    edges=[]
    for r in subset["raw_relations"]:
        if r["cui1"] not in ids or r["cui2"] not in ids:raise ValueError("Relation endpoint absent")
        # REL/RELA is the relationship that CUI2/AUI2 has to CUI1/AUI1.
        # Retain atom fields: projection must not hide atom-specific assertions.
        edges.append({"source":r["cui2"],"target":r["cui1"],"predicate_code":r["rela"] or r["rel"],
          "rel":r["rel"],"rela":r["rela"],"source_id":source_id,"source_vocabulary":r["source"],
          "raw_record":dict(r),"direction_basis":DIRECTION_SOURCE,
          "scope":"Concept projection of raw concept/atom assertion; source-specific code meaning not expanded"})
    return {"graph_id":"umls:"+release,"layer":"bottom","embedding_model":embedding_model,
      "review_status":"unreviewed","nodes":nodes,"edges":edges,
      "provenance":{"release":release,"source_vocabularies":subset["source_vocabularies"],
         "input_sizes":subset.get("input_sizes"),"direction_documentation":DIRECTION_SOURCE},
      "limitations":["Actual licensed release not validated by code execution alone",
        "Raw REL/RELA codes preserved, not interpreted as new medical predicates",
        "Concept projection retains original atom fields","No Neo4j persistence in this converter"]}
