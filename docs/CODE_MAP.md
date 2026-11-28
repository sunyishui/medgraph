# 按数据流读代码

先看 scripts/run_multidoc_mesh.py，再进入 repro/method_pipeline.py 的 run_method。

1. 读文档：data/multidoc_mesh/top_documents.json 和 middle_documents.json 分别包含不同的两篇论文。
2. 分块：repro/document_chunking.py；真实模型调用经 repro/local_backend.py 和 bounded_local_backend.py。
3. 实体抽取：working/creat_graph_with_description.py 的 extract_entities_with_description；作者原版可对照 upstream 同名文件。
4. 中层图内关系：使用模型抽取并检查端点。实体名称、类型、描述被向量化，来源保留在节点和边。
5. MeSH 底层：repro/mesh_graph.py 使用官方范围说明和 broaderDescriptor，不编造治疗关系。
6. 跨层连接：repro/cross_layer.py 比较实体内容向量；REFERENCE 与 DEFINITION 分开标注。
7. 上层图内关系：repro/reference_relations.py 将用户实体与匹配参考内容一起交给模型。
8. 图组装：repro/graph_assembly.py 用图ID隔离同名实体，为每个上层子图形成检索视图。
9. 标签层级：repro/tag_tree.py 的 build；知识图谱三层与摘要层级是不同结构。
10. 检索：tag_tree.route 向下选图；entity_retrieval.rank_entities 排序；expand_neighbours 扩展邻域。
11. 回答与回升：retrieval_pipeline.py 生成初答；tag_tree.refine 沿同一条下降路径逆序修订。
12. 查看与保存：scripts/render_multidoc_graph.py、persist_multidoc_graph.py。

所有步骤的真实记录在 runs/multidoc_mesh/events.json；本轮的选图路径、实体排序、上下文和修订保存在 result.json。
原函数与补写函数不要混为一谈；当前适配和限制在 README 与运行说明中单独记录。
