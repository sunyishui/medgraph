# MedGraphRAG 多文档 MeSH 小规模实验

## 原文证据修复模式（2026-12-06）

[修复进度与阶段停点](docs/REPAIR_STATUS.md) · [实际完整运行结果](experiments/repair_20261206/full_run_summary.json) · [本轮回答](experiments/repair_20261206/full_run_answer.txt)。

修复模式已完成一次真实完整运行：37 节点、202 条边，双路径检索，原文证据与来源可回查；101 项程序测试通过。202 条边中有 184 条相似度候选，语义质量仍待核查。支持 `--repair --stop-after relations` 在指定阶段保存并退出。当前停下等待分阶段确认，未更新 Neo4j。下方数字和回答属于历史基线。


## 故障定位与对照实验（2026-11-29）

新增独立实验材料：[中文报告导航](experiments/diagnosis_20261128/README_先读.md) · [问题定位](experiments/diagnosis_20261128/reports/01_问题定位报告.md) · [实际对照结果](experiments/diagnosis_20261128/reports/03_对照实验结果.md) · [上传与运行说明](experiments/diagnosis_20261128/GITHUB_README.md)。包含11次真实本地模型请求、完整中间记录及161条候选关联；原始基线保持不变。医学正确性尚未经过专家核验。


这是用于学习 MedGraphRAG 原理、阅读源码和观察实际数据流的实验仓库。包含作者原代码、补充实现、测试及已保存的真实运行结果。

原论文方法来源：[Medical-Graph-RAG](https://github.com/ImprintLab/Medical-Graph-RAG)。固定版本：d8040c7485ffbc74ef3cce07492beabb68ae150b。

## 当前已经跑出的结果

| 层级 | 输入 | 实体节点 |
|---|---|---:|
| 上层 | 2 篇待检索论文的短摘要片段 | 8 |
| 中层 | 另 2 篇参考论文的短摘要片段 | 10 |
| 底层 | MeSH 官方术语与说明 | 20 |

实际图谱共 38 个节点、184 条边，已写入 Neo4j 并读回核对。模型完成了检索、初答及沿原摘要路径的一次回升修订。75 项程序测试通过，不代表医学准确性通过。

## 先看哪里

- [代码阅读地图](docs/CODE_MAP.md)
- [真实图谱页面](runs/multidoc_mesh/三层知识图谱.html)：下载仓库后用浏览器打开，GitHub 文件预览不会执行网页。
- [图谱截图](runs/multidoc_mesh/三层知识图谱_预览.png)
- [实际回答](runs/multidoc_mesh/answer.txt)
- [运行核查](runs/multidoc_mesh/verification.json)
- [数据来源与许可](DATA_SOURCES.md)

## 代码结构

- upstream/：作者固定版本源码，保留原许可和文件头。
- working/：最小修正副本，处理括号解析、结束标记、输入截断和实体向量内容等。
- repro/：补充的方法模块，包括分块、跨层匹配、参考增强关系、图组装、标签层级、检索和模型适配。
- scripts/：实际运行、数据获取、可视化和数据库脚本。
- tests/：格式、结构、流程及错误检查测试。
- data/multidoc_mesh/：小规模真实文献片段和 MeSH 下载快照。
- runs/multidoc_mesh/：真实输出、模型请求和响应、图谱、答案与核查记录。

## 方法和运行边界

这是 MeSH 替代 UMLS 的适配实验，不是作者原配置或论文成绩的复现。

- 本地生成模型：Qwen2.5-3B-Instruct Q4_K_M；向量模型：BAAI/bge-small-en-v1.5。
- 使用短摘要，不是全文；每块最多提取 5 个实体、3 条原始关系。
- 部分语义分块、标签和参考增强提示依据论文补写。
- MeSH 分类不等同 UMLS 语义类型，连接底层时放宽类型条件；0.6 阈值尚未针对新向量模型校准。
- 输出存在连接过密、引用未对齐、答案引用编号错误等问题，错误保留并标记。
- 模型请求缓存来自实际推理，不是模拟结果。命中缓存时事件会记录。
- 数据和模型结果未经临床验证，不能用于诊疗决策。

## 安装与测试

Python 3.12；已验证的本地运行环境是 Windows。仅查看保存图谱不需要安装模型。

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -B -m unittest discover -s tests -v

Windows 控制台如遇字符编码报错，在 PowerShell 中先设置：

    $env:PYTHONIOENCODING='utf-8'

## 重新执行实验

1. 运行配置初始化，生成仅供本机使用的配置文件和目录：

       .venv\Scripts\python.exe scripts/init_local_config.py

2. 从官方来源准备模型和 llama.cpp CPU 服务二进制。可用 scripts/download_model3b.py 下载并校验权重。
   将 Windows llama-server.exe 及配套文件放入 runtime/llama-b12567/；模型权重放入 models/。
   本机模型服务地址为 127.0.0.1:8768，密钥读取本机 .local_config.json。

3. 使用项目根目录 Run-MultiDoc-MeSH.ps1，或分别运行：

       .venv\Scripts\python.exe scripts/start_local_model.py --model 3b
       .venv\Scripts\python.exe scripts/run_multidoc_mesh.py
       .venv\Scripts\python.exe scripts/render_multidoc_graph.py

4. Neo4j 是可选持久化步骤：按自己实例修改本机配置中的地址和密码，再运行 scripts/persist_multidoc_graph.py。
   仓库未包含数据库、模型权重、缓存、运行环境和任何本机实际密钥。

模型来源：
- https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF
- https://github.com/ggml-org/llama.cpp

历史脚本保留作排错参考，可能依赖当时的旧输出目录；当前实验入口以 scripts/run_multidoc_mesh.py 为准。
原始本地报告见 [LOCAL_RUN_REPORT](docs/LOCAL_RUN_REPORT.md)。许可与署名见 [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md)。
