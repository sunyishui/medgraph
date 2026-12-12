# 方法边界与设计

## 原论文的方法和实验

论文 2.1：先做命题与语义切分，实体表示为 name/type/context，type 使用 UMLS 语义类型。顶层是用户文档；RepoGraph 上层是论文/教材，下层是 UMLS。相邻层按内容 embedding 相似度产生 reference-of、definition-of 链接，并利用参考内容生成顶层实体之间的关系。

论文 2.2：每个顶层 chunk 图生成医学标签摘要，以相对 top20% 阈值与组内成对条件迭代聚合，最多 12 层。查询生成标签后逐层选择最相似分支，目标图内按查询相似度取实体，再扩展邻域；初始回答沿同一标签祖先路径逐层修订。这一标签层级不同于三层知识来源，不能混为“三层=三次检索”。

论文 3.1–3.2：用户数据采用 MIMIC-IV；RepoGraph 采用 MedC-K（文中称含 480 万论文、3 万教材），另含 FakeHealth、PubHealth 证据和 UMLS。构图 Llama3-70B、embedding text-embedding-3-large。9 个医学多选测试集、2 个事实核查集、DiverseHealth。实验取 top60；文中写 16-hop，正文也有“nearest triple neighbours”表述。GPT-4 使用 4 层，其余使用 5 层；默认阈值 .5。

以上语料数字是论文对语料的描述，不是本次下载或建图统计，也不足以证明作者公开了全量对应图谱、清洗产物和每条关系的构建日志。

## 公开代码与补充重建

已读官方 run.py、retrieve.py、utils.py、data_chunk.py、creat_graph.py、three_layer_import.py 等相关入口和函数。当前公开入口以平面摘要选图和两次回答为主，没有据此核实论文完整的层级路由。utils.ref_link 则使用相同标签集合、严格大于 .6；这与论文默认 .5 不同。用户仓库 repro 中重建了标签树、路径改写和三层组装，属于补充实现。

本次不改原 baseline。新增标识/名称索引只输出 CONCEPT_CANDIDATE，保留 source_id、候选理由、歧义与截断。标准 ID 必须显式包含 namespace 和字符串 code；映射后的类型需交集，原始 PrimeKG 类型不能直接冒充 UMLS TUI。名称相同不自动产生 SAME_AS；embedding 候选也不自动成为证据支持。

## 当前扩展设计

顶层 Synthea 病例、PrimeKG 加独立文献的中层、UMLS 底层，是受控数据替代的工程复现，不是原论文数据/指标复现。PrimeKG 结构化边仅是图谱事实，绝不能当作指南原文。

保持：chunk 图、标签层级、自顶向下路由、目标图实体检索、邻域扩展、沿同一路径向上改写。拟替换：大规模图谱共享存储与按需查询、候选索引、批量持久化。候选过滤会改变候选集合，必须与原余弦规则对照，不能宣称完全语义等价。

当前尚未把新索引接入 run_method，也未替换全量组装；因此不能将现有系统描述为已完成的大规模三层系统。
