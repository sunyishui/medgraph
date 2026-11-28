"""Supplementary orchestration; external callbacks must use real models in live runs."""
import json
from repro.entity_retrieval import rank_entities,expand_neighbours

class UnreviewedGraph(ValueError):pass

def validate_graph(graph, *, allow_unreviewed=False):
    if graph.get("review_status")!="approved" and not allow_unreviewed:
        raise UnreviewedGraph("Extraction has not passed source review")
    nodes=graph["nodes"];edges=graph["edges"];ids=[n["id"] for n in nodes]
    if not ids or len(ids)!=len(set(ids)):raise ValueError("Empty graph or duplicate IDs")
    for n in nodes:
        if not n.get("source_id") or not n.get("embedding"):raise ValueError("Missing node source or vector")
    seeds=graph.get("seed_node_ids")
    if seeds is not None and (not seeds or len(seeds)!=len(set(seeds)) or not set(seeds)<=set(ids)):
        raise ValueError("Invalid graph retrieval seeds")
    for e in edges:
        if e["source"] not in ids or e["target"] not in ids:raise ValueError("Invalid relationship endpoint")
        if not e.get("source_id"):raise ValueError("Missing relationship source")

def retrieve_and_answer(question,*,tree,graphs,query_tags,embed,answer,refine,
                        neighbour_mode,neighbour_limit,directed,top_n=60,allow_unreviewed=False):
    """Route->rank->expand->initial answer->reverse SAME route. No synthetic fallback."""
    if not question.strip():raise ValueError("Empty question")
    if not graphs:raise ValueError("No graphs")
    # Refuse invalid inputs before any external semantic callback.
    for graph in graphs.values():validate_graph(graph,allow_unreviewed=allow_unreviewed)
    route=tree.route(query_tags(question))
    gid=route["graph_id"]
    if gid not in graphs:raise ValueError("Selected leaf has no graph")
    graph=graphs[gid]
    seeds=graph.get("seed_node_ids")
    candidates=graph["nodes"] if seeds is None else [n for n in graph["nodes"] if n["id"] in set(seeds)]
    ranked=rank_entities(embed(question),candidates,top_n)
    expanded=expand_neighbours([x["id"] for x in ranked],graph["edges"],
             mode=neighbour_mode,limit=neighbour_limit,directed=directed)
    selected={n["id"] for n in expanded["nodes"]}
    context={"graph_id":gid,"nodes":[{k:v for k,v in n.items() if k not in {"embedding","raw_descriptor","raw_concept"}} for n in graph["nodes"] if n["id"] in selected],"edges":expanded["edges"]}
    # Source fields stay in structured context; rendering never strips them.
    initial=answer(question,json.dumps(context,ensure_ascii=False))
    if not isinstance(initial,str) or not initial.strip():raise ValueError("Empty initial response")
    def checked_refine(prompt):
        result=refine(prompt)
        if not isinstance(result,str) or not result.strip():raise ValueError("Empty refined response")
        return result
    final,steps=tree.refine(question,initial,route,checked_refine)
    return {"experimental_unreviewed":allow_unreviewed,"route":route,"ranked_entities":ranked,"neighbourhood":expanded,"context":context,
            "initial_response":initial,"refinement_steps":steps,"response":final,
            "scope":"Supplementary pipeline; successful execution does not establish semantic accuracy",
            "not_implemented_here":["question tagging semantics","initial answer semantics",
                "reference-enhanced user graph construction","evaluation"]}
