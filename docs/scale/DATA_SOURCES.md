# 数据来源与实际可用性

审计时间：2026-12-12。

| 来源 | 本次实际状态 | 使用边界 |
|---|---|---|
| 用户 Windows PrimeKG CSV | D: 路径在当前 Linux 不可访问；未读取用户文件 | 本地版本、校验和、完整规模全部未知 |
| PrimeKG Dataverse kg.csv，file ID 6180620 | 已取 0–2097151 字节公开前缀，保留 23,551 条完整记录；元信息全文件 981,751,236 字节 | 前缀仅 gene/protein，非临床样本；不是用户文件，不冒充全图 |
| UMLS MRCONSO/MRSTY/MRREL | 当前可访问输入目录未找到 | 不能据此断言用户电脑没下载；需要实际文件和 release |
| MRDEF | 未找到；已改为可选 | 没有定义时保留空数组，不生成定义 |
| 仓库 data/multidoc_mesh | 已存在 top_documents.json、middle_documents.json、mesh_terms.json 等 | 是此前受控小实验，不是 Synthea，也不是真实 UMLS |
| Synthea | 未下载或生成 | 须使用合成病例实际 CSV/结构化输出，不能复用测试 fixture 充当病例实验 |
| 高血压/糖尿病指南 | 尚未新增、核验和接入 | 当前不声称具备指南证据层 |

## PrimeKG

官方：https://github.com/mims-harvard/PrimeKG
论文：https://www.nature.com/articles/s41597-023-01960-3
数据：https://doi.org/10.7910/DVN/IXA7BM
文件：https://dataverse.harvard.edu/api/access/datafile/6180620

已从实际下载前缀核实 12 列：relation、display_relation、x_index、x_id、x_type、x_name、x_source、y_index、y_id、y_type、y_name、y_source。标识全程按字符串处理；x_index 不等于 CUI。当前前缀 source 为 NCBI，type 为 gene/protein。是否含症状、检查、治疗及其覆盖比例，需要完整数据或按关系分层样本，不能从前缀推断。

官方 README 提供 UMLS/MONDO 映射处理脚本线索，但并不意味着每个 kg.csv 节点都直接带 CUI。未核实的 MONDO→CUI 映射不得用作 SAME_AS。

已读取官方 README license 段：代码 MIT 与数据使用条款分开。此次 Dataverse API latestVersion 为 2.1，license 字段为 CC0-1.0；完整返回保存在 runs/scale_audit_20261212/primekg_dataverse_metadata.json。不能将其解释为所有上游数据库在任何用途下都无独立条件；本次没有重新分发原 CSV 或 SQLite。

官方 README 当前推荐其后继 OptimusKG。本任务以现有 PrimeKG 为暂定候选继续，不因新名称直接更换路线。未取得临床类型统计与 UMLS 映射覆盖之前，既不认定 PrimeKG 最佳，也不据蛋白前缀判定它不适合。

## UMLS

格式文档：https://www.ncbi.nlm.nih.gov/books/NBK9685/
字段文档：https://www.nlm.nih.gov/research/umls/knowledge_sources/metathesaurus/release/columns_data_elements.html

MRCONSO：名称、同义词、CUI、SAB、CODE；MRSTY：TUI/类型；MRREL：原始 REL/RELA 及来源、方向信息；MRDEF：可选原始定义。已有提取器只读显式允许来源、英文且未 suppress 的概念。保留原始关系字段，不把所有关系改为 RELATED_TO。许可受 UMLS 与具体来源条款约束，不上传 RRF、抽取出的许可数据、密钥。

## 证据层后续选择标准

优先公开原文、发布机构与版本可核查的高血压/糖尿病指南或论文。保存 document_id、title、url、publisher、date/version、原文片段与偏移、适用条件、抽取模型与参数。原始指南段落和 PrimeKG 关系分别标记 evidence_text 与 structured_kg，不互相替代。
