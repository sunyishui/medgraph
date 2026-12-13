"""Replay existing unreviewed MeSH tree. Raw questions replace query tagging for this diagnostic."""
import json,sys
from pathlib import Path
from fastembed import TextEmbedding
from repro.tag_tree import TagTree,TagNode
from repro.entity_retrieval import expand_neighbours,rank_entities

out=Path(sys.argv[1])
base=Path('runs/multidoc_mesh')
def read(p):
    return json.loads(p.read_text(encoding='utf8'))
model=TextEmbedding('BAAI/bge-small-en-v1.5',cache_dir='cache/fastembed',threads=2)
def embed(s):
    return next(model.embed([s])).tolist()
t=TagTree(embed,None)
saved=read(base/'tag_tree.json')
t.nodes={k:TagNode(**v) for k,v in saved['nodes'].items()}
t.roots=saved['roots']
graphs=read(base/'assembled_graphs.json')['graphs']
rows=[]
for target,q in read(out/'vector_only'/'probe.json')['questions'].items():
    route=t.route({'Question':q})
    for option in route['path'][-1]['candidates']:
        g=graphs[t.nodes[option['node_id']].graph_id]
        nodes={n['id']:n for n in g['nodes']}
        seeds=g.get('seed_node_ids') or list(nodes)
        ranked=rank_entities(embed(q),[nodes[k] for k in seeds],3)
        sub=expand_neighbours([r['id'] for r in ranked],g['edges'],mode='count',limit=16,directed=False)
        def docs(items):
            return sorted({nodes[n]['source_id'] for n in items if nodes[n]['source_id'].startswith('PMC')})
        present=docs(nodes)
        selected=docs(n['id'] for n in sub['nodes'])
        rows.append(dict(candidate=option,context_ids=[n["id"] for n in sub["nodes"]],target=target,route=route,leaf_sources=present,ranked=ranked,expanded_sources=selected))
        print(target,target in present,target in selected)
(out/'route_compare.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
