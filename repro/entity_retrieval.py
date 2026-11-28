"""Paper-sized entity ranking and configurable graph-neighbour expansion.
The paper's '16-hop' wording versus '16 nearest neighbours' remains documented;
callers MUST choose hops or count explicitly. No silent reinterpretation.
"""
from collections import deque
from repro.tag_tree import cosine
def rank_entities(query_vector,nodes,top_n=60):
    if top_n<1:raise ValueError("top_n must be positive")
    scored=[{"id":n["id"],"score":cosine(query_vector,n["embedding"])} for n in nodes]
    return sorted(scored,key=lambda n:(-n["score"],n["id"]))[:top_n]
def expand_neighbours(seeds,edges,*,mode,limit,directed):
    if mode not in {"hops","count"} or limit<0:raise ValueError("Explicit supported mode and nonnegative limit required")
    adjacency={}
    for edge in edges:
        a,b=edge["source"],edge["target"]
        adjacency.setdefault(a,set()).add(b)
        if not directed:adjacency.setdefault(b,set()).add(a)
    distances={s:0 for s in sorted(set(seeds))};queue=deque(distances);neighbours=0
    while queue:
        a=queue.popleft();depth=distances[a]
        if mode=="hops" and depth>=limit:continue
        for b in sorted(adjacency.get(a,())):
            if b in distances:continue
            if mode=="count" and neighbours>=limit:break
            distances[b]=depth+1;neighbours+=1;queue.append(b)
    included=set(distances)
    return {"nodes":[{"id":n,"distance":d} for n,d in sorted(distances.items(),key=lambda x:(x[1],x[0]))],
      "edges":[e for e in edges if e["source"] in included and e["target"] in included],
      "configuration":{"mode":mode,"limit":limit,"directed":directed}}
