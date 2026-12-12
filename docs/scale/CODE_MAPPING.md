# 论文—公开代码—当前实现对应表

核查日期：2026-12-12。论文：ACL 2025，2025.acl-long.1381，第 2 节、第 3.1–3.2 节、附录 A。
用户仓库基线：`2dc7f8f17745b90867b84cb649141b019be307df`。
官方仓库核查快照：`d8040c7485ffbc74ef3cce07492beabb68ae150b`。
官方仓库当前内容不是论文发表时的固定快照，不能仅凭现在的文件认定所有代码都是原始实验使用代码。

| 机制 | 论文 | 官方快照代码 | 用户仓库实际代码 | 审计结论 |
|---|---|---|---|---|
| 段落命题与语义切分 | 2.1.1、附录 A | data_chunk.py:run_chunk；agentic_chunker.py | repro/document_chunking.py；upstream/agentic_chunker.py | 有可注入模型的补充实现；真实模型仍需配置 |
| name/type/context 实体 | 2.1.1 | creat_graph.py:creat_metagraph；creat_graph_with_description.py | working/creat_graph_with_description.py；repro/local_backend.py | working 有历史解析与输入修补；不能等同原版 |
| 三层链接 | 2.1.2 | utils.py:ref_link；three_layer_import.py | repro/cross_layer.py；repro/graph_assembly.py | 原代码标签集合相同且 cosine > .6；论文实验默认 .5；当前仍全量比较 |
| 参考辅助关系生成 | 2.1.2 | creat_graph.py 与 utils.py 的参考上下文路径 | repro/reference_relations.py；repro/method_pipeline.py | 补充链路确实把关联参考放入关系生成输入；不能靠通过格式测试证明医学正确 |
| 标签层级与 top20% 合并 | 2.2.1 | summerize.py 生成摘要；run.py 未串联论文式完整层级 | repro/tag_tree.py:TagTree | 用户补充实现，保留 complete-link、相对阈值、层级事件 |
| 自顶向下路由 | 2.2.2 | retrieve.py:seq_ret 为对 Summary 平面逐项 LLM 评分 | TagTree.route；repro/retrieval_pipeline.py | 不能把官方 seq_ret 直接称作完整论文路由 |
| top60、邻域 | 2.2.2、3.2 | utils.py:ret_context 返回 gid 内关系，未实现查询 top60 | repro/entity_retrieval.py | 当前 rank_entities 按查询向量排序；hops/count 显式选择 |
| 沿原路径向上改写 | 2.2.3 | utils.py:get_response 两次模型调用（本图回答+引用改写） | TagTree.refine | 官方入口不是已核实的多层反向路径；用户代码有重建实现 |
| UMLS 提取 | RepoGraph 底层 | three_layer_import.py 文本入口不能证明 RRF 已导入 | repro/umls_subset.py、umls_graph.py；scripts/convert_umls_subset.py | 原已存在，不重复重写；本次 MRDEF 改可选 |
| Neo4j 持久化 | 工程实现 | three_layer_import.py 有清库路径 | scripts/persist_multidoc_graph.py | 老脚本绑定固定输出、逐条写、关系白名单降级 RELATED_TO，不用于大规模导入 |
| PrimeKG 审计 | 本次工程新增 | 无对应论文机制 | repro/primekg.py；scripts/audit_scale_inputs.py | 磁盘暂存与统计，不是 U-Retrieval |
| 标识/名称候选索引 | 本次工程新增 | 非原相似度规则 | repro/concept_candidates.py | 独立替代候选模块，尚未接入 run_method；不冒充基线 |
