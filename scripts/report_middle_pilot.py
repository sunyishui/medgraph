import json,pathlib,sys,textwrap,subprocess
from PIL import Image,ImageDraw,ImageFont
from neo4j import GraphDatabase
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))
from repro.quality import audit_graph
O=P/"runs/middle_pilot";g=json.loads((O/"graph.json").read_text(encoding="utf-8"))
audit=audit_graph(g);g["quality_audit"]=audit;g["usable_as_valid_knowledge_graph"]=False
(O/"graph.json").write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding="utf-8")
(O/"quality_audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
cfg=json.loads((P/".local_config.json").read_text())
with GraphDatabase.driver(cfg["neo4j_uri"],auth=(cfg["neo4j_user"],cfg["neo4j_password"])) as driver:
    driver.execute_query("MATCH (a)-[r]->(b) WHERE a.gid=$gid AND b.gid=$gid SET r.review_status='rejected',r.review_reason='Model explicitly disavows source support; manual source check failed' RETURN count(r) AS quarantined",gid=g["gid"])
    driver.execute_query("MATCH (n) WHERE n.gid=$gid SET n.review_status='requires_manual_review'",gid=g["gid"])
# Prevent future runs from promoting the same invalid model edge into the database.
f=P/"scripts/write_middle_pilot.py";s=f.read_text(encoding="utf-8")
needle='model=TextEmbedding('
gate='''from repro.quality import audit_graph
candidate={"nodes":[{"name":e["entity_name"]} for e in data["entities"]],
 "edges":[{"source":r["src"],"target":r["tgt"],"context":r["description"]} for r in data["relationships"]]}
check=audit_graph(candidate)
(O/"prewrite_quality_audit.json").write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding="utf-8")
if check["status"]=="failed":raise RuntimeError("Model graph rejected before writing; inspect prewrite_quality_audit.json")
'''
if 'prewrite_quality_audit.json' not in s:s=s.replace(needle,gate+needle,1)
f.write_text(s,encoding="utf-8")
# A visualization of the ACTUAL rejected output, never a hand-constructed successful graph.
im=Image.new("RGB",(1280,650),"#f6f7fb");d=ImageDraw.Draw(im)
font=r"C:\Windows\Fonts\msyh.ttc"
def ft(n):return ImageFont.truetype(font,n)
d.text((42,25),"真实论文 → 本地模型 → Neo4j：本轮是失败样本",font=ft(28),fill="#172033")
d.text((42,76),"运行链路已执行；模型关系未通过语义检查，已隔离，不用于检索回答。",font=ft(20),fill="#b42318")
positions={"DIETARY AND EXERCISE PROGRAMS":(300,240),"BLOOD PRESSURE":(970,240)}
for n in g["nodes"]:
    x,y=positions.get(n["name"],(640,240))
    d.rounded_rectangle((x-200,y-70,x+200,y+70),radius=18,fill="white",outline="#52688c",width=2)
    lines=textwrap.wrap(n["name"],25)
    for i,line in enumerate(lines):d.text((x-180,y-42+i*25),line,font=ft(19),fill="#172033")
    d.text((x-180,y+38),"模型实体：待人工检查",font=ft(16),fill="#666666")
d.line((503,240,765,240),fill="#c62828",width=4)
d.polygon([(765,240),(750,231),(750,249)],fill="#c62828")
d.text((545,198),"RELATED_TO",font=ft(20),fill="#c62828")
d.text((565,265),"关系已拒绝",font=ft(19),fill="#c62828")
d.rounded_rectangle((42,365,1238,475),radius=12,fill="#fff0ee",outline="#f2a29b")
d.text((60,378),"为什么失败？",font=ft(21),fill="#b42318")
d.text((60,415),"模型的关系描述声称原文不支持这条关系，而原文结论讨论了饮食与运动干预降低血压。",font=ft(18),fill="#75281e")
d.text((42,510),"来源 DOI："+g["source_document"],font=ft(18),fill="#344054")
d.text((42,548),"模型：Qwen2.5-1.5B Q4_K_M  |  实际写入/读回：2 实体、1 关系（已隔离）",font=ft(18),fill="#344054")
d.text((42,586),"未完成：有效中层建图、真实 UMLS 底层、三层连接、完整 U-Retrieval 实验。",font=ft(18),fill="#344054")
im.save(O/"实际输出_未通过质量检查.png")
status={"upstream_commit":"d8040c7485ffbc74ef3cce07492beabb68ae150b","upstream_modified":False,
 "portable_java":"verified","llama_cpu_runtime":"verified","model_weights":"verified SHA256","neo4j":"actual connection and APOC/GDS verified",
 "embedding":"actual 384-dimensional vectors verified","real_middle_pilot":{"nodes":len(g["nodes"]),"edges":len(g["edges"]),"quality":"failed; edge quarantined"},
 "unit_tests":17,"test_scope":"Algorithmic/format tests on explicitly synthetic test fixtures, not paper metrics",
 "umls":"User submitted application; waiting approval; no substitution",
 "method_completion":"partial; no full three-layer run or benchmark"}
(P/"runs/preparation_status.json").write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(status,ensure_ascii=False),flush=True)

