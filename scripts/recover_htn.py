"""Recover induced edges from an intact ordered node export; never append to a partial file."""
import sys, sqlite3, json, time
from pathlib import Path
from collections import Counter

def recover(db, out):
    start=time.perf_counter()
    nodes=[json.loads(s) for s in (out/'nodes.jsonl').read_text(encoding='utf8').splitlines()]
    idx={n['id']:i for i,n in enumerate(nodes)}
    assert len(idx)==len(nodes)==10000 and nodes[0]['name'].lower()=='hypertension'
    c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    assert all(dict(r)==nodes[idx[r['id']]] for r in c.execute('select * from nodes') if r['id'] in idx)
    counts={k:Counter() for k in (454,1000,5000,10000)}
    near=set()
    far=set()
    temp=out/'edges_recovered.tmp'
    with temp.open('w',encoding='utf8') as f:
        for scanned,(a,b,p,row) in enumerate(c.execute('SELECT source,target,predicate,row_number FROM edges NOT INDEXED'),1):
            i,j=idx.get(a),idx.get(b)
            if i is None or j is None: continue
            if min(i,j)==0: near.add(max(i,j))
            if min(i,j)<454: far.add(max(i,j))
            f.write(json.dumps([i,j,p,row])+'\n')
            for k,v in counts.items():
                if max(i,j)<k: v[p]+=1
    assert scanned==8100128 and near==set(range(1,454)) and far.issuperset(range(454,10000))
    sizes=[dict(nodes=k,edges=sum(v.values()),relations=v,types=Counter(n['type'] for n in nodes[:k])) for k,v in counts.items()]
    assert sum(1 for _ in temp.open(encoding='utf8'))==sizes[-1]['edges']
    temp.replace(out/'edges_recovered.jsonl')
    result=dict(seed=nodes[0]['id'],scanned=scanned,sizes=sizes,seconds=time.perf_counter()-start,edge_file='edges_recovered.jsonl')
    (out/'scale.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print([(r['nodes'],r['edges']) for r in sizes],result['seconds'])
if __name__=='__main__':
    recover(Path(sys.argv[1]),Path(sys.argv[2]))
