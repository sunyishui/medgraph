# 第一阶段运行说明

当前阶段纯 Python 标准库处理 PrimeKG，原有测试还需要 numpy。真实模型入口仍需要原 requirements 与本地模型配置；本环境尚未配置 Neo4j、OpenAI SDK、fastembed 或模型权重，不执行伪造模型推理。

## Windows 本地完整审计

在仓库根目录、Python 3.10+ 下执行（每次换一个不存在的输出目录）：

```powershell
python scripts/audit_scale_inputs.py --primekg "D:\ChatGPT\Projects\医疗\external_kg_inputs\kg.csv" --umls-dir "D:\ChatGPT\Projects\医疗\external_kg_inputs\UMLS" --output "runs/scale_local_audit_01"
```

UMLS 目录不存在时仍能完成 PrimeKG 统计，并明确报告缺少 UMLS，退出码 2 是阻塞状态，不是 CSV 审计必然失败。只有存在且唯一的三个必需 RRF 文件才报告 inputs_present_not_fully_validated；存在状态仍不等于完整内容通过校验。

磁盘预算：SQLite 保留原始 CSV 行，索引与字符串标识会明显放大存储，不能按输入大小估算为一倍。公开 2 MB 前缀暂存约 17 MB；不能直接线性外推全图。先用 --max-rows 100000 测量。此参数限制文件前缀行数，不限制节点数，也不是疾病专题抽样。

```powershell
python scripts/audit_scale_inputs.py --primekg "D:\ChatGPT\Projects\医疗\external_kg_inputs\kg.csv" --umls-dir "D:\ChatGPT\Projects\医疗\external_kg_inputs\UMLS" --max-rows 100000 --output "runs/scale_local_prefix_01"
python -m unittest discover -s tests -v
```

输出包括 environment.json、primekg/audit.json、primekg/primekg.sqlite。数据库中 nodes 以 [source,type,id] 字符串组合作键，edges 保留 source/target/predicate/raw_json/row_number。反向边单独保留；同向同谓词重复边去重，统计重复次数；同标识不同名称保存在 node_variants。原始行编号是 CSV 记录号，不一定等于物理行号。

## 只运行公开前缀验证

```bash
python scripts/fetch_primekg_prefix.py --output ../external_kg_inputs/primekg-prefix.csv
python scripts/audit_scale_inputs.py --primekg ../external_kg_inputs/primekg-prefix.csv --umls-dir ../external_kg_inputs/UMLS --output runs/public_prefix_02
```

下载入口需要 curl 可执行程序；Python urllib 在本环境返回过 403，因此实际实现使用 curl 跟随 Dataverse 重定向。prefix 数据不能用于临床覆盖结论。本次实际前缀只包含 protein_protein。

## UMLS

必需 MRCONSO.RRF、MRSTY.RRF、MRREL.RRF；可选 MRDEF.RRF。需要 release、来源白名单和已核实 CUI 列表。现有 scripts/convert_umls_subset.py 可复用，参数以 --help 为准；不得把 TEST fixture 输入当真实 UMLS。

## 错误与恢复

- 路径不存在：当前 Linux 无法读 Windows D:，必须在有数据的机器执行或提供可访问副本。
- 目的目录存在：换新目录；工具不会覆盖历史实验。
- CSV schema/行格式错误：audit.json 记录 failed，不把部分结果标为完成。
- 处理中断：保留已提交 SQLite 和 incomplete 状态；当前不支持断点续扫，需重跑新目录。每十万条有效行附近提交并写进度。
- 类型不一致：候选索引会拒绝链接；需要显式类型映射，不通过取消约束绕过。
- 检索入口的底层缺失：阻塞；不要以 MeSH 或测试向量伪装真实 UMLS。

旧 requirements.txt 全环境安装尚未验证；不要据本次单元测试声称依赖安装全部成功。
