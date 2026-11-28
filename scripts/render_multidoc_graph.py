import json,pathlib
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/multidoc_mesh"
g=json.loads((O/"view_graph.json").read_text(encoding="utf-8"))
sources=json.loads((O/"sources.json").read_text(encoding="utf-8"))
payload=json.dumps({"graph":g,"sources":sources},ensure_ascii=False).replace("</","<\\/")
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MedGraph 多文档三层知识图谱</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f3ed;color:#183548;font:15px "Microsoft YaHei","Segoe UI",sans-serif}
header{padding:28px 32px;background:#fffefa;border-bottom:1px solid #ccd8d5}h1{font:30px Georgia,"Microsoft YaHei",serif;margin:10px 0}p{line-height:1.7}small{color:#61737d;letter-spacing:2px}
.notice{padding:12px 32px;background:#fff0d6;font-size:14px}.tools{padding:16px 32px;display:flex;gap:15px;align-items:center;flex-wrap:wrap}
input[type=search]{width:290px;padding:10px;font:inherit;border:1px solid #b8cbc5;border-radius:5px}
button{padding:10px 16px;cursor:pointer;color:#183548;background:transparent;border:1px solid #183548;border-radius:5px}
main{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:16px;padding:0 24px 24px}.canvas,aside{background:#fffefa;border:1px solid #d5ded9;border-radius:8px}.canvas{overflow:auto}
svg{display:block;min-width:940px;width:100%}aside{padding:22px;align-self:start;position:sticky;top:10px;overflow-wrap:anywhere}aside h2{font-size:18px}aside p{white-space:pre-wrap;font-size:14px}code{font-size:12px;white-space:pre-wrap}a{color:#087d7b}
.edge{fill:none;stroke:#8a9fa8;stroke-width:1.3;opacity:.28;cursor:pointer}.edge.cross{stroke:#168c87;opacity:.4}.edge:hover{stroke:#bc6b0e;opacity:1;stroke-width:3}.node{cursor:pointer}.node text{fill:#fff;font-size:11px;pointer-events:none}.node:focus rect{stroke:#efb53d;stroke-width:3}.dim{opacity:.12}.selected rect{stroke:#efb53d;stroke-width:3}
footer{padding:18px 32px;border-top:1px solid #d5ded9;color:#61737d;font-size:13px}@media(max-width:900px){main{grid-template-columns:1fr}aside{position:static}}
</style><header><small>MEDGRAPH / ACTUAL RUN</small><h1>多文档三层知识图谱</h1><p id="summary"></p><p>点击实体或连线，查看实际描述和来源。上层与中层使用不同论文，底层使用 MeSH 官方术语。</p></header>
<div class="notice">实验输出 · 未经医学语义审核 · MeSH 替代 UMLS。相似度连接不代表文献已支持相关结论。</div>
<div class="tools"><input id="search" type="search" aria-label="搜索节点" placeholder="搜索名称、来源或描述"><label><input id="cross" type="checkbox">只显示跨层连接</label><button id="reset">重置</button><button id="download">下载图谱</button></div>
<main><div class="canvas"><svg id="graph" aria-label="实际三层图谱"></svg></div><aside><h2 id="title">查看实体与关系</h2><p id="body">选择一个节点查看模型描述或 MeSH 官方说明。选择连线查看引用匹配或关系描述。</p><code id="source"></code><p><a id="link" hidden target="_blank" rel="noreferrer">打开原始来源</a></p><hr><p id="counts"></p><a href="answer.txt">查看本轮生成的回答</a></aside></main>
<footer>读取实际运行图谱，无模拟节点。布局仅用于分层展示，不代表语义距离。原始文档、图及模型记录保存在项目中。</footer>
<script>const DATA=__DATA__,g=DATA.graph,sources=DATA.sources;
const svg=document.getElementById('graph'),NS='http://www.w3.org/2000/svg',names={top:'上层 · 待检索文档',middle:'中层 · 参考文献',bottom:'底层 · MeSH'},colors={top:'#254b74',middle:'#087d7b',bottom:'#9c6517'};
const nodes=new Map(g.nodes.map(n=>[n.id,n])),positions=new Map,groups=new Map,lines=[];
const docs=new Map([...sources.top_documents,...sources.middle_documents].map(d=>[d.id,d]));
const counts=Object.fromEntries(['top','middle','bottom'].map(l=>[l,g.nodes.filter(n=>n.layer===l).length]));
const height=Math.max(650,Math.max(...Object.values(counts))*53+130);svg.setAttribute('viewBox','0 0 1240 '+height);
document.getElementById('summary').textContent=sources.top_documents.length+' 篇上层文档 / '+sources.middle_documents.length+' 篇参考文献 / '+counts.bottom+' 个 MeSH 术语 / '+g.nodes.length+' 个节点 / '+g.edges.length+' 条边';
document.getElementById('counts').textContent='上层 '+counts.top+' 节点，中层 '+counts.middle+' 节点，底层 '+counts.bottom+' 节点。跨层连接 '+g.edges.filter(e=>e.kind==='cross_layer_candidate').length+' 条。';
function el(tag,attrs,parent=svg){const n=document.createElementNS(NS,tag);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,v);parent.appendChild(n);return n}
const defs=el('defs',{}),marker=el('marker',{id:'arrow',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:5,markerHeight:5,orient:'auto-start-reverse'},defs);el('path',{d:'M 0 0 L 10 5 L 0 10 z',fill:'#718c96'},marker);
['top','middle','bottom'].forEach((layer,index)=>{const list=g.nodes.filter(n=>n.layer===layer),x=200+index*415;
el('text',{x:x,y:38,'text-anchor':'middle',fill:colors[layer],'font-size':18,'font-weight':'bold'}).textContent=names[layer];
list.forEach((n,i)=>positions.set(n.id,{x:x,y:90+(i+.5)*(height-140)/list.length}));});
g.edges.forEach(e=>{const a=positions.get(e.source),b=positions.get(e.target);if(!a||!b)return;
const same=a.x===b.x,dir=b.x>a.x?1:-1,x1=a.x+(same?122:dir*122),x2=b.x+(same?122:-dir*122),mid=same?a.x+185:(x1+x2)/2;
const path=el('path',{d:'M '+x1+' '+a.y+' C '+mid+' '+a.y+', '+mid+' '+b.y+', '+x2+' '+b.y,class:'edge'+(e.kind==='cross_layer_candidate'?' cross':''),'marker-end':'url(#arrow)'});
el('title',{},path).textContent=e.description||e.type||'Relation';path.onclick=()=>showEdge(e);lines.push({path:path,e:e});});
g.nodes.forEach(n=>{const p=positions.get(n.id),group=el('g',{class:'node',tabindex:0,role:'button','aria-label':n.name||n.local_id||n.id});
el('rect',{x:p.x-120,y:p.y-18,width:240,height:36,rx:8,fill:colors[n.layer]},group);
const label=n.name||n.local_id||n.id;el('text',{x:p.x,y:p.y+4,'text-anchor':'middle'},group).textContent=label.length>32?label.slice(0,30)+'…':label;
el('title',{},group).textContent=label+'\\n'+n.source_id;group.onclick=()=>showNode(n);group.onkeydown=e=>{if(e.key==='Enter')showNode(n)};groups.set(n.id,group);});
function detail(title,body,source,url){document.getElementById('title').textContent=title;document.getElementById('body').textContent=body;document.getElementById('source').textContent=source||'';const a=document.getElementById('link');a.hidden=!url;if(url&&/^https?:/.test(url))a.href=url;}
function showNode(n){const connected=new Set([n.id]);g.edges.filter(e=>e.source===n.id||e.target===n.id).forEach(e=>{connected.add(e.source);connected.add(e.target)});
groups.forEach((x,id)=>{x.classList.toggle('dim',!connected.has(id));x.classList.toggle('selected',id===n.id)});
lines.forEach(({path,e})=>path.style.opacity=e.source===n.id||e.target===n.id?'1':'.06');
const d=docs.get(n.source_id);detail(n.name||n.local_id,n.context||n.description||'未提供描述',(n.types||[]).join(', ')+'\\n'+n.source_id+(d?'\\n'+d.title:''),n.source_url||(d&&d.source_url));}
function showEdge(e){const a=nodes.get(e.source),b=nodes.get(e.target);detail(e.type||e.predicate||'层内关系',(a.name||a.local_id)+' → '+(b.name||b.local_id)+'\\n\\n'+(e.description||'实体语义相似度候选匹配')+(e.unaligned_reference_ids&&e.unaligned_reference_ids.length?String.fromCharCode(10)+'注意：部分模型引用与关系端点未对齐。':'')+(e.similarity!==undefined?'\\n相似度：'+e.similarity.toFixed(4):''),e.source_id+(e.reference_source_id?'\\n引用：'+e.reference_source_id:''),null)}
document.getElementById('reset').onclick=()=>{groups.forEach(x=>x.classList.remove('dim','selected'));lines.forEach(({path})=>path.style.opacity='');document.getElementById('search').value='';};
document.getElementById('cross').onchange=x=>lines.forEach(({path,e})=>path.style.display=x.target.checked&&e.kind!=='cross_layer_candidate'?'none':'');
document.getElementById('search').oninput=x=>{const q=x.target.value.toLowerCase();groups.forEach((n,id)=>n.classList.toggle('dim',!JSON.stringify(nodes.get(id)).toLowerCase().includes(q)));};
document.getElementById('download').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(g,null,2)],{type:'application/json'}));a.download='actual-multidoc-graph.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
</script></html>"""
(O/"三层知识图谱.html").write_text(html.replace("__DATA__",payload),encoding="utf-8")
print("Graph page saved",g["counts"],flush=True)
