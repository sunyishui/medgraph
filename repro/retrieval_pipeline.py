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
                        neighbour_mode,neighbour_limit,directed,top_n=60,allow_unreviewed=False,
                        route_count=1,refine_answer=True):
    """Route->rank->expand->initial answer->reverse SAME route. No synthetic fallback."""
    if not question.strip():raise ValueError("Empty question")
    if not graphs:raise ValueError("No graphs")
    # Refuse invalid inputs before any external semantic callback.
    for graph in graphs.values():validate_graph(graph,allow_unreviewed=allow_unreviewed)
    if type(route_count) is not int or route_count<1:raise ValueError("Positive route count required")
    if route_count>1 and refine_answer:raise ValueError("Multi-route refinement requires evidence-aware synthesis; disable summary-only refinement")
    tags=query_tags(question)
    routes=[tree.route(tags)] if route_count==1 else tree.routes(tags,route_count)
    route=routes[0]
    gids=[r["graph_id"] for r in routes]
    if any(gid not in graphs for gid in gids):raise ValueError("Selected leaf has no graph")
    gid=gids[0]
    if len(gids)==1:graph=graphs[gid]
    else:
        nodes={};edges={};seeds=[]
        for selected_gid in gids:
            view=graphs[selected_gid]
            for n in view["nodes"]:
                if n["id"] in nodes and nodes[n["id"]]!=n:raise ValueError("Conflicting shared node")
                nodes[n["id"]]=n
            for e in view["edges"]:edges[json.dumps(e,sort_keys=True)]=e
            seeds.extend(view.get("seed_node_ids",[n["id"] for n in view["nodes"]]))
        graph={"nodes":list(nodes.values()),"edges":list(edges.values()),"seed_node_ids":list(dict.fromkeys(seeds))}
        validate_graph({**graph,"review_status":"unreviewed" if allow_unreviewed else "approved"},allow_unreviewed=allow_unreviewed)
    seeds=graph.get("seed_node_ids")
    candidates=graph["nodes"] if seeds is None else [n for n in graph["nodes"] if n["id"] in set(seeds)]
    query_vector=embed(question)
    ranking_budgets={}
    if len(gids)==1:
        ranked=rank_entities(query_vector,candidates,top_n)
        ranking_budgets[gid]=top_n
    else:
        if type(top_n) is not int or top_n<len(gids):
            raise ValueError("Entity budget must allocate at least one seed per selected route")
        ranked=[]
        for i,selected_gid in enumerate(gids):
            view=graphs[selected_gid]
            quota=top_n//len(gids)+(1 if i<top_n%len(gids) else 0)
            ranking_budgets[selected_gid]=quota
            seed_ids=set(view.get("seed_node_ids",[n["id"] for n in view["nodes"]]))
            ranked.extend(rank_entities(query_vector,[n for n in view["nodes"] if n["id"] in seed_ids],quota))
        ranked=sorted({n["id"]:n for n in ranked}.values(),key=lambda n:(-n["score"],n["id"]))
    expanded=expand_neighbours([x["id"] for x in ranked],graph["edges"],
             mode=neighbour_mode,limit=neighbour_limit,directed=directed)
    selected={n["id"] for n in expanded["nodes"]}
    context={"graph_id":gid,"graph_ids":gids,"nodes":[{k:v for k,v in n.items() if k not in {"embedding","raw_descriptor","raw_concept"}} for n in graph["nodes"] if n["id"] in selected],"edges":expanded["edges"]}
    # Source fields stay in structured context; rendering never strips them.
    initial=answer(question,json.dumps(context,ensure_ascii=False))
    if not isinstance(initial,str) or not initial.strip():raise ValueError("Empty initial response")
    def checked_refine(prompt):
        result=refine(prompt)
        if not isinstance(result,str) or not result.strip():raise ValueError("Empty refined response")
        return result
    if refine_answer:
        if len(routes)>1:raise ValueError("Multi-route refinement requires evidence-aware synthesis; disable summary-only refinement")
        final,steps=tree.refine(question,initial,route,checked_refine)
    else:final,steps=initial,[]
    return {"experimental_unreviewed":allow_unreviewed,"route":route,"routes":routes,"ranking_budgets":ranking_budgets,"refinement_policy":"summary_path" if refine_answer else "disabled_no_grounded_summary","ranked_entities":ranked,"neighbourhood":expanded,"context":context,
            "initial_response":initial,"refinement_steps":steps,"response":final,
            "scope":"Supplementary pipeline; successful execution does not establish semantic accuracy",
            "not_implemented_here":["question tagging semantics","initial answer semantics",
                "reference-enhanced user graph construction","evaluation"]}
