"""Run from project root with PYTHONUTF8=1. SQLite source is read-only."""
import json, sqlite3, time, hashlib, sys
from pathlib import Path
from collections import Counter

def build(db, out):
    start = time.perf_counter()
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    q = con.execute
    seeds = q("SELECT id FROM nodes WHERE lower(name)='hypertension' AND type='disease'").fetchall()
    if len(seeds)!=1:
        raise ValueError('Check hypertension seed')
    seed = seeds[0][0]
    nodes = {r['id']:dict(r) for r in q('SELECT * FROM nodes')}
    def links(key):
        return q('SELECT source,target,predicate,row_number FROM edges WHERE source=? OR target=?',(key,key))
    def others(key):
        return {r['target'] if r['source']==key else r['source'] for r in links(key)}
    one = others(seed)-{seed}
    two = set()
    for n in sorted(one):
        two.update(others(n))
    two.difference_update(one|{seed})
    order = [seed]+sorted(one)+sorted(two,key=lambda x:hashlib.sha256(x.encode()).digest())
    order = order[:10000]
    idx = {k:i for i,k in enumerate(order)}
    sizes = sorted({min(len(order),n) for n in [1+len(one),1000,5000,10000]})
    counts = {n:Counter() for n in sizes}
    out.mkdir(exist_ok=True,parents=True)
    with (out/'nodes.jsonl').open('w',encoding='utf8') as f:
        for k in order:
            print(json.dumps(nodes[k],ensure_ascii=False),file=f)
    print('nodes',sizes,'pool',len(two),flush=True)
    with (out/'edges.jsonl').open('w',encoding='utf8') as f:
        for i,key in enumerate(order):
            for a,b,p,row in q('SELECT source,target,predicate,row_number FROM edges WHERE source=?',(key,)):
                if b not in idx:
                    continue
                j = idx[b]
                print(json.dumps([i,j,p,row]),file=f)
                for n in sizes:
                    if max(i,j)<n:
                        counts[n][p]+=1
    summary = dict(seed=seed,full_nodes=len(nodes),one=len(one),two_pool=len(two),
                   sizes=[dict(nodes=n,edges=sum(c.values()),relations=c,types=Counter(nodes[k]['type'] for k in order[:n])) for n,c in counts.items()],
                   seconds=time.perf_counter()-start)
    (out/'scale.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print([(s['nodes'],s['edges']) for s in summary['sizes']],summary['seconds'])

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
