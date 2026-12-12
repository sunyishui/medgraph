# 真实执行记录

## 已运行

环境：Linux x86_64，Python 3.12.16；numpy 可用。Neo4j 驱动、fastembed、openai、torch、transformers 在首次审计时均不可用；没有连接 Neo4j，没有调用 LLM，没有运行病例回答。

| 检查 | 实际结果 | 证据 |
|---|---|---|
| 修改前 unittest | 75 项通过，0.026 秒 | runs/scale_audit_20261212/baseline_tests.txt |
| 增量修改后 unittest（第一轮） | 86 项通过，0.027 秒 | runs/scale_audit_20261212/tests.txt（最终重跑会更新时长） |
| compileall | repro 与新增入口编译通过 | 命令执行退出 0；不是完整依赖安装证明 |
| Windows 路径检查 | present=false | preflight/environment.json |
| UMLS 文件扫描 | 三个必需 RRF 与可选 MRDEF 均未找到 | preflight/environment.json |
| 公开 CSV 前缀审计 | 23,551 行；11,867 唯一节点；23,551 唯一有向边 | public_prefix/primekg/audit.json |
| 前缀数据异常 | 必需字段缺失 0；无效行 0；重复有向边 0；名称冲突 0 | 同上 |
| 暂存耗时/大小 | 单次测量 0.916 秒；SQLite 17,223,680 字节 | 同上；不是 Neo4j 时间/空间 |

CSV 前缀转换后文件 SHA256：05e5f01db2220117649ce574ac0ae544e5959523b088a317b9b363555c42cf23。来源与范围见 public_prefix_source.json。这个输入文件本身被完整扫描，但它仅是公开完整 kg.csv 的字节前缀；audit.json 的 full_file 只指传入的前缀 CSV 全文件。不能把它当全量 PrimeKG。

全部 23,551 条边都是 protein_protein，端点类型全部 gene/protein，来源 NCBI。这是文件顺序偏差，不是临床覆盖结论。

## 测试性质

新增 tests/test_primekg.py 验证 CSV 字符串 ID、不合并反向边、重复边统计、字段缺失、名称变体、前缀截断、输出防覆盖和失败状态。tests/test_concept_candidates.py 验证相邻层方向、namespace、类型约束、歧义保留、预算截断和重复 ID 拒绝；UMLS 测试确认缺少 MRDEF 时没有定义也能提取。

这些是明确的人工格式样例，不是医学正确率实验。原有 75 项测试也不能证明原论文效果已复现。

公开范围下载首次通过 curl 成功；最初 urllib 重复验证返回 HTTP 403，已把可重复下载入口改用 curl，实际复跑结果见 fetch_reproduction.json。

## 未完成，禁止填入估算指标

Neo4j 导入与读回、Synthea 病例转换、真实 UMLS 子图、指南证据提取、三层完整回答、1k/5k/10k 分级建图检索、向量 RAG/单层图/三层图可比评测、内存峰值、检索耗时、引用准确率均未完成。公开前缀虽然超过 10k 实体，仍不属于“中等规模三层系统已通过”。

后续评价问题必须保存参考文档和可核查片段。召回率以人工核实相关片段集合为分母；精确率按返回片段是否支持问题评价；回答支持性和引用正确性逐事实标注。方法比较共享证据集、问题集、生成模型、上下文预算和硬件。任何无标准参考的模型自评分数不得伪装人工金标准。
