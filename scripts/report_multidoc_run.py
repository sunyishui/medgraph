import json,pathlib
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/multidoc_mesh"
status=json.loads((O/"status.json").read_text(encoding="utf-8"))
audit=json.loads((O/"graph_audit.json").read_text(encoding="utf-8"))
sources=json.loads((O/"sources.json").read_text(encoding="utf-8"))
text="# 多文档 MeSH 三层图谱：实际运行\n\n当前状态："+status["status"]+"。\n\n## 实际数据\n\n"
for layer,title in [("top_documents","上层待检索文档"),("middle_documents","中层参考文献")]:
 text+="### "+title+"\n\n"
 for d in sources[layer]:text+="- "+d["id"]+"："+d["title"]+"。仅使用摘要前部完整句子，不是全文。\n"
 text+="\n"
text+="底层：MeSH 官方 RDF 术语、范围说明及父级关系，原始下载快照保存，无 UMLS。\n\n## 实际图谱规模\n\n"
for k,v in audit["node_counts"].items():text+="- "+k+" 层："+str(v)+" 个节点。\n"
for k,v in audit["edge_counts"].items():text+="- "+k+"："+str(v)+" 条边。\n"
text+="- 实际两段跨层路径："+str(audit["actual_three_layer_path_count"])+" 条；这是候选匹配，不是医学支持证明。\n\n"
text+="## 怎么看和怎么运行\n\n双击本目录的 三层知识图谱.html；点击节点、边查看实际内容与来源，可搜索并单独显示跨层边。\n"
text+="view_graph.json 是全图；assembled_graphs.json 保存含向量的检索视图；events.json 保存模型输入和输出；sources.json 保存文献来源。\n"
text+="项目根目录 Run-MultiDoc-MeSH.ps1 可重复运行；核心入口 scripts/run_multidoc_mesh.py。相同实际请求缓存会复用，命中时明确标注。\n\n"
text+="## 与论文的差异\n\n"
text+="- MeSH替换UMLS；MeSH到底层匹配不要求UMLS语义类型相等，使用相似度0.6阈值，引用边可能很密集。\n"
text+="- 使用4篇文献短摘要，非病例，非完整文献库；每块抽取限制5实体和3原始关系，以适配本地3B模型。\n"
text+="- 作者抽取任务与解析函数保留，输出适配为JSON再转元组；分块、标签、参考增强提示为本项目重建。\n"
text+="- 图谱未经医学语义审核，可能错误；不能据此声称复现论文性能或用于诊疗。\n"
text+="- 若有限模型上下文需要分批阅读证据，或自由文本输出达到上限，事件中记录，不称完整可靠答案。\n\n"
if (O/"neo4j_readback.json").exists():text+="Neo4j 已实际写入并读回，见 neo4j_readback.json。\n"
(O/"运行说明.md").write_text(text,encoding="utf-8")
(P/"README.md").write_text(text+"\n此前UMLS等待方案已被用户授权的MeSH方案替代；旧记录保留。\n",encoding="utf-8")
print("Summary saved",status["status"],audit["node_counts"])
