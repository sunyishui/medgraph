# 系统结构与最小改动集合

现有入口 scripts/run_method.py → LocalBackend → repro.method_pipeline.run_method。
后者串联 document_chunking、reference_relations、graph_assembly、TagTree、retrieval_pipeline。模型由 LocalBackend 回调注入，可替换，不依赖 125B。

本次已落地：

- repro/primekg.py：CSV → SQLite 节点、名称变体、原谓词有向边与原始行；audit.json 精确去重/缺失统计。已有目录拒绝覆盖，失败明确记录，支持相同输入在新目录重跑。
- scripts/audit_scale_inputs.py：路径与依赖检查，真实 CSV 存在才执行统计；缺失必需输入返回退出码 2。
- scripts/fetch_primekg_prefix.py：有上限的公开 CSV 字节范围下载；要求 HTTP 206，保留完整行与来源哈希。不是临床代表性采样器。
- repro/concept_candidates.py：相邻层显式标识索引与同类型名称索引，候选状态不提升为同义或证据；候选上限与溢出显式记录。
- 现有 UMLS 提取：MRDEF 可缺省，定义空缺不编造；MRCONSO/MRSTY/MRREL 保持必需。

尚需的最小后续修改：

1. 新增 Synthea CSV 适配，区分 patient、condition、observation、medication；保留就诊、时间、值、单位和原字段。先读取真实导出确认字段。
2. PrimeKG SQLite → 统一记录/Neo4j 分批 UNWIND，run_id 命名空间、节点唯一约束、节点和边读回校验，禁止全库清空。原 predicate 与原始方向必须保留。
3. UMLS 按相关 source/code 或已核实映射确定 CUI 再调用已有子集提取器；需要 release 与允许来源清单。PrimeKG MONDO 到 CUI 不可仅靠字符串前缀猜测。
4. 修改 graph_assembly，共享 lower catalog、独立顶层视图；避免每个病例 deepcopy 全下层。需要配合数据库邻接查询和节点/边预算。
5. reference_candidates 与 assembly 使用同一可配置策略，避免匹配两次并产生不一致。保留原规则作为小规模对照。
6. 保留 TagTree/route/refine，新增可追溯病例—概念—原文证据上下文，单独验证输出引用。

复杂度风险：原相邻层匹配约 O(T*M+M*B)，组装约 O(P*(M+B+E)) 的复制；TagTree 首轮摘要对仍为 O(P²)。节点数不是唯一瓶颈指标，病例/chunk 数同样需要记录。

当前 PrimeKG 暂存不是 Neo4j 导入，候选索引不是 U-Retrieval，格式测试不是医学质量评估。
