"""Inspect actual two-hop PrimeKG paths without interpreting associations as advice."""
import json,sys,re
from pathlib import Path
from collections import Counter
out=Path(sys.argv[1])
meta=json.loads((out/'scale.json').read_text())
nodes=[json.loads(s) for s in (out/'nodes.jsonl').read_text(encoding='utf8').splitlines()]
terms=r'\b(dash|diet|exercise|fasting|sodium restriction|time.restricted eating)\b'
hits={i:n['name'] for i,n in enumerate(nodes) if re.search(terms,n['name'],re.I)}
counts=Counter()
first={}
second=[]
for line in (out/meta['edge_file']).open():
    i,j,p,r=json.loads(line)
    if i==0:
        first[j]=(p,r)
    if j in hits and 0<i<454:
        second.append((i,j,p,r))
    for k in (454,1000,5000,10000):
        counts[k]+=max(i,j)<k
assert all(counts[d['nodes']]==d['edges'] for d in meta['sizes'])
assert set(first)==set(range(1,454))
paths=[]
for i,j,p,r in second:
    rel,row=first[i]
    paths.append(dict(ids=[0,i,j],names=[nodes[k]['name'] for k in (0,i,j)],relations=[rel,p],csv_rows=[row,r]))
result=dict(regex=terms,hits=hits,counts=counts,path_count=len(paths),examples=paths[:5])
(out/'path_check.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(result)
