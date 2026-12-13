"""Known-document rank diagnostic. This is not U-Retrieval."""
import json,sys,time,os
from pathlib import Path
import numpy as np
from fastembed import TextEmbedding

questions = {
    'PMC6031728':'Which hypertension study compared dietary education with a combined home exercise program?',
    'PMC11181626':'Which trial assessed time restricted eating in primary hypertension?',
    'PMC11902993':'Which study compared a salt free diet and DASH for hypertension?',
    'PMC12008643':'Which study examined sodium reduction and ten year cardiovascular risk?'
}
def run(out, data):
    docs = [r for layer in ('top','middle') for r in json.loads((data/(layer+'_documents.json')).read_text(encoding='utf8'))]
    assert set(questions)=={d['id'] for d in docs} and len(docs)==4
    os.environ['HF_HUB_OFFLINE']='1'
    model=TextEmbedding('BAAI/bge-small-en-v1.5',cache_dir='cache/fastembed',threads=2)
    def enc(strings):
        x=np.array(list(model.embed(strings,batch_size=64)))
        return x/np.linalg.norm(x,axis=1,keepdims=True)
    vec=enc(list(questions.values()))
    base=enc([d['text'] for d in docs])
    ids=[d['id'] for d in docs]
    ranks=[]
    sizes=[0]+[s['nodes'] for s in json.loads((out/'scale.json').read_text())['sizes']]
    nodes=[json.loads(x) for x in (out/'nodes.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(nodes)==max(sizes)
    start=time.perf_counter()
    for a in range(0,len(nodes),512):
        group=nodes[a:a+512]
        base=np.vstack((base,enc([n['type']+' '+n['name'] for n in group])))
        ids.extend(n['id'] for n in group)
    elapsed=time.perf_counter()-start
    for n in sizes:
        scores=vec@base[:n+4].T
        for key,row in zip(questions,scores):
            order=np.argsort(-row,kind='stable')
            ranks.append(dict(nodes=n,pmcid=key,rank=int(np.where(order==ids.index(key))[0][0])+1,
                              best=[(ids[j],float(row[j])) for j in order[:5]]))
        print(n,[r['rank'] for r in ranks[-4:]],flush=True)
    (out/'probe.json').write_text(json.dumps(dict(questions=questions,embedding_seconds=elapsed,ranks=ranks),indent=2),encoding='utf8')

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
