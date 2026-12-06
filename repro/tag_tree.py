"""Paper section 2.2: tag-summary hierarchy and top-down route.

No LLM, embedding model or graph backend is hardcoded. Callers provide real
embedding and summarization functions. Small hand-built vectors belong only
in tests. Dynamic threshold and complete-link decisions are recorded.
"""
from dataclasses import dataclass,asdict
from itertools import combinations
import math
import numpy as np
@dataclass
class TagNode:
    id:str
    tags:dict
    children:list
    level:int
    graph_id:str|None=None

def cosine(a,b):
    a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
    d=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/d) if d else 0.0

class TagTree:
    def __init__(self,embed,summarize,max_levels=12,*,min_similarity=None):
        if max_levels<1:raise ValueError("max_levels must be positive")
        if min_similarity is not None and (not math.isfinite(min_similarity) or not -1<=min_similarity<=1):raise ValueError("Invalid absolute similarity floor")
        self.min_similarity=min_similarity
        self.embed=embed;self.summarize=summarize;self.max_levels=max_levels
        self.nodes={};self.roots=[];self.events=[];self._vectors={}
    def vectors(self,tags):
        if not tags:return []
        result=[]
        for k,v in sorted(tags.items()):
            text=f"{k}: {v}"
            if text not in self._vectors:self._vectors[text]=self.embed(text)
            result.append(self._vectors[text])
        return result
    def similarity(self,a,b):
        va=self.vectors(a);vb=self.vectors(b)
        return sum(cosine(x,y) for x in va for y in vb)/(len(va)*len(vb)) if va and vb else 0.
    def build(self,graphs):
        self.nodes={};self.events=[];self._vectors={}
        if not graphs:raise ValueError("At least one graph required")
        current=[]
        for gid,tags in sorted(graphs.items()):
            if not tags:raise ValueError(f"No tags for graph {gid}")
            nid="leaf:"+gid
            self.nodes[nid]=TagNode(nid,tags,[],0,gid);current.append(nid)
        for level in range(1,self.max_levels):
            if len(current)<2:break
            pairs=[(self.similarity(self.nodes[a].tags,self.nodes[b].tags),a,b) for a,b in combinations(current,2)]
            ordered=sorted(pairs,key=lambda x:(-x[0],x[1],x[2]))
            # Finite pair set: ceil(20% * count). Include ties at cutoff to avoid arbitrary exclusion.
            retained=max(1,math.ceil(.2*len(ordered)))
            dynamic_threshold=ordered[retained-1][0]
            threshold=dynamic_threshold if self.min_similarity is None else max(dynamic_threshold,self.min_similarity)
            sim={frozenset((a,b)):s for s,a,b in pairs}
            groups=[{n} for n in current]
            for score,a,b in ordered:
                if score<threshold:continue
                ga=next(g for g in groups if a in g);gb=next(g for g in groups if b in g)
                if ga is gb:continue
                merged=ga|gb
                if all(sim[frozenset((x,y))]>=threshold for x,y in combinations(merged,2)):
                    groups.remove(ga);groups.remove(gb);groups.append(merged)
            next_layer=[];merges=[]
            for group in sorted(groups,key=lambda g:sorted(g)):
                ids=sorted(group)
                if len(ids)==1:
                    next_layer.append(ids[0]);continue
                tags=self.summarize([self.nodes[x].tags for x in ids])
                if not tags:raise ValueError("Empty synthesized summary")
                nid=f"level{level}:group{len(merges)}"
                self.nodes[nid]=TagNode(nid,tags,ids,level)
                next_layer.append(nid);merges.append({"parent":nid,"children":ids})
            self.events.append({"level":level,"pair_count":len(pairs),"top_fraction":.2,"cutoff":threshold,"dynamic_cutoff":dynamic_threshold,"absolute_floor":self.min_similarity,"ties":"included","merges":merges})
            if len(next_layer)==len(current):break
            current=next_layer
        self.roots=sorted(current)
        return self
    def route(self,query_tags):
        if not self.roots:raise ValueError("Tree not built")
        path=[];choices=self.roots
        while choices:
            scored=[(self.similarity(query_tags,self.nodes[n].tags),n) for n in choices]
            scored.sort(key=lambda x:(-x[0],x[1]))
            score,nid=scored[0]
            path.append({"node_id":nid,"score":score,"candidates":[{"node_id":n,"score":s} for s,n in scored]})
            choices=self.nodes[nid].children
        return {"graph_id":self.nodes[path[-1]["node_id"]].graph_id,"path":path}
    def routes(self,query_tags,count=1):
        """Rank leaves directly, keeping the actual ancestor path of each leaf.
        Multi-leaf search is an explicit alternative to greedy single-path search.
        """
        if type(count) is not int or count<1:raise ValueError("Positive route count required")
        if not self.roots:raise ValueError("Tree not built")
        parents={child:nid for nid,node in self.nodes.items() for child in node.children}
        leaves=[n for n in self.nodes.values() if n.graph_id is not None]
        leaves.sort(key=lambda n:(-self.similarity(query_tags,n.tags),n.id))
        routes=[]
        for leaf in leaves[:count]:
            chain=[leaf.id]
            while chain[-1] in parents:chain.append(parents[chain[-1]])
            path=[];choices=self.roots
            for nid in reversed(chain):
                scored=sorted(((self.similarity(query_tags,self.nodes[n].tags),n) for n in choices),key=lambda x:(-x[0],x[1]))
                path.append({"node_id":nid,"score":self.similarity(query_tags,self.nodes[nid].tags),
                             "candidates":[{"node_id":n,"score":v} for v,n in scored]})
                choices=self.nodes[nid].children
            routes.append({"graph_id":leaf.graph_id,"path":path,"policy":"global_leaf_similarity"})
        return routes
    def refine(self,question,initial_response,route,call_llm):
        """Use the SAME descent path, leaf parent first; one real call per ancestor."""
        response=initial_response;steps=[]
        for item in reversed(route["path"][:-1]):
            node=self.nodes[item["node_id"]]
            prompt="QUESTION: "+question+"\nLAST RESPONSE: "+response+"\nSUMMARY: "+str(node.tags)+"\nAdjust the response using the updated information. Preserve source identifiers. Do not invent facts."
            response=call_llm(prompt)
            steps.append({"node_id":node.id,"input_summary":node.tags,"response":response})
        return response,steps
    def export(self):
        return {"nodes":{k:asdict(v) for k,v in self.nodes.items()},"roots":self.roots,"clustering_events":self.events,"interpretation":"complete-link on current-level summaries; top20% order-statistic cutoff, ties included; forest retained when max_levels reached"}
