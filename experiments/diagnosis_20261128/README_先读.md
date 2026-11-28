# MedGraphRAG 故障定位：先读这里

本轮冻结基线并完成11次真实本地推理，以及同图检索、阈值、Embedding字段和标签树结构实验。
原项目347个文件未修改。没有付费调用或大规模下载。结论包含不改善和副作用，不只展示成功。

1. [六问题定位报告](reports/01_问题定位报告.md)
2. [原论文、原代码与适配差异](reports/02_原论文_代码_适配差异表.md)
3. [实际对照实验结果](reports/03_对照实验结果.md)
4. [修复前后实际输出](reports/04_修复前后实际输出.md)
5. [科研分析](reports/05_科研分析.md)
6. [脚本、命令和修改记录](reports/06_修改记录与命令.md)
7. [代码行号和证据导航](reports/07_代码与证据导航.md)

机器表格：
- results/all_161_cross_layer_links.csv：完整161条候选，包含名称/类型/描述/来源/相似度/依据。
- results/combined_experiment_table.csv：主要实验汇总。
- results/integrity_verification.json：基线未修改和全部调用完成核查。
- traces/：完整中间数据链。
- model_calls/：所有新请求和原始响应。
- baseline/：冻结原始代码、文献和结果，未复制密钥。
- runtime_logs/：新实验日志。

重要：探针覆盖不是医学正确性；ID合法不是证据支持；语义筛查不是专家金标准；单案例单seed不能外推平均效果。
