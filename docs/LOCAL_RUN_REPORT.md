# 多文档 MeSH 三层图谱：实际运行

当前状态：completed_actual_multidoc_run。

## 实际数据

### 上层待检索文档

- PMC6031728：The Effects of Diet Alone or in Combination with Exercise in Patients with Prehypertension and Hypertension: a Randomized Controlled Trial。仅使用摘要前部完整句子，不是全文。
- PMC11181626：Effects of DASH diet with or without time-restricted eating in the management of stage 1 primary hypertension: a randomized controlled trial。仅使用摘要前部完整句子，不是全文。

### 中层参考文献

- PMC11902993：Which is more effective in hypertension?: Salt-free diet vs DASH diet.。仅使用摘要前部完整句子，不是全文。
- PMC12008643：Dietary sodium reduction lowers 10-year atherosclerotic cardiovascular disease risk score: Results from the DASH-sodium trial.。仅使用摘要前部完整句子，不是全文。

底层：MeSH 官方 RDF 术语、范围说明及父级关系，原始下载快照保存，无 UMLS。

## 实际图谱规模

- middle 层：10 个节点。
- top 层：8 个节点。
- bottom 层：20 个节点。
- WITHIN_LAYER：10 条边。
- HAS_BROADER_TERM：13 条边。
- REFERENCE：21 条边。
- DEFINITION：140 条边。
- 实际两段跨层路径：306 条；这是候选匹配，不是医学支持证明。

## 怎么看和怎么运行

双击本目录的 三层知识图谱.html；点击节点、边查看实际内容与来源，可搜索并单独显示跨层边。
view_graph.json 是全图；assembled_graphs.json 保存含向量的检索视图；events.json 保存模型输入和输出；sources.json 保存文献来源。
项目根目录 Run-MultiDoc-MeSH.ps1 可重复运行；核心入口 scripts/run_multidoc_mesh.py。相同实际请求缓存会复用，命中时明确标注。

## 与论文的差异

- MeSH替换UMLS；MeSH到底层匹配不要求UMLS语义类型相等，使用相似度0.6阈值，引用边可能很密集。
- 使用4篇文献短摘要，非病例，非完整文献库；每块抽取限制5实体和3原始关系，以适配本地3B模型。
- 作者抽取任务与解析函数保留，输出适配为JSON再转元组；分块、标签、参考增强提示为本项目重建。
- 图谱未经医学语义审核，可能错误；不能据此声称复现论文性能或用于诊疗。
- 若有限模型上下文需要分批阅读证据，或自由文本输出达到上限，事件中记录，不称完整可靠答案。

Neo4j 已实际写入并读回，见 neo4j_readback.json。

此前UMLS等待方案已被用户授权的MeSH方案替代；旧记录保留。
