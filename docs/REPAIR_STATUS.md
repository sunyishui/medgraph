# 分阶段修复进度

日期：2026-12-06。基线提交：2dc7f8f17745b90867b84cb649141b019be307df。
分支：fix/source-grounded-repair-20261206。PR：https://github.com/sunyishui/medgraph/pull/1

## 当前停点

第二阶段“抽取与关系的原文依据核查”已经完成并暂停。
已检查 17 个实体、10 条原始关系、2 条参考增强关系及 24 个原文覆盖项。
两条参考增强关系均未通过本轮审核；居家运动等信息在答案中保留，不等于已被正确结构化。
详细结果见 [语义核查报告](../experiments/repair_20261206/semantic_review/README.md)。

下一阶段拟修复抽取与关系语义，等待用户明确继续。本阶段没有修改生产图谱，没有新模型推理，也未更新 Neo4j。

## 本阶段实际结果

- 输入：2 篇上层短文献、2 篇参考短文献、20 个 MeSH 术语。
- 两篇上层文献各生成 1 条参考增强关系，结构检查无错误；两条关系均仍标记 requires_semantic_review。
- 图谱共 37 节点、202 条边：18 条层内边、184 条相似度候选跨层边。候选边不是医学支持证明。
- 两条检索路径均进入上下文，四篇论文来源均进入检索上下文。
- 模型选择 8 个原文证据句；程序补回相同来源的 6 个上下文句，最终保留 14 句，全部可回查原文。
- 回答保留家庭运动、限时进食及降压效果尚不明确的限定。
- 最终成功一轮耗时约 181.891 秒：33 个模型调用步骤，其中 9 次新推理、24 次精确缓存回放。不是 33 次新推理。
- 完整测试 101 项通过，0 失败、0 错误；包括四项阶段暂停检查。

原始记录：experiments/repair_20261206/full_run_inspection.json.gz。
可直接查看：full_run_summary.json、full_run_answer.txt。
压缩检查包省略数值向量数组及重复术语原始记录，保留实际模型请求/响应、源段落、图身份与边、失败尝试及请求缓存。

## 修复代码：设计层、结构层、代码层

| 问题 | 设计决策 | 结构及代码入口 | 已验证范围 |
|---|---|---|---|
| 命题阶段丢失信息 | 修复模式直接使用原始段落抽取并保留来源 | method_pipeline.run_method 的 extraction_input | 四篇片段完成实际抽取；原意及覆盖仍须逐条核查 |
| 字符边界饱和 | 检查字符串边界，最多两次显式放宽重生成 | bounded_local_backend.structured | 实际拦截标题 80 字符边界；有界重处理测试通过 |
| 单路径遗漏另一篇 | 多叶路径检索，每条路径独立分配种子预算 | TagTree.routes / retrieve_and_answer | 本例两条路径与四篇论文来源进入上下文 |
| 来源丢失、编造 | 模型只选证据 ID，程序渲染原文与真实来源 | grounded_answer / GroundedLocalBackend | 非法或跨来源 ID 拒绝；14 句原文回查通过 |
| 限定信息遗漏 | 保留已选来源的完整输入片段 | grounded_answer.answer_evidence | 本例补回不明确、可行性及减钠信息；输出会更冗长 |
| 弱相关强制聚类 | 增加可配置绝对相似度下限 | TagTree(min_similarity=...) | 构造测试通过；0.5 尚未独立校准 |
| 相似边冒充定义 | MeSH 匹配明确使用 TERMINOLOGY_CANDIDATE | cross_layer.reference_candidates | 候选身份明确；没有建立关系正确率 |
| 关系请求超上下文 | 仅压缩重复来源元数据和长 ID，返回后恢复真实 ID | GroundedLocalBackend.relation_call | 两次实际关系请求成功，各生成 1 条关系 |
| 阶段之间自动推进 | 增加 stop_after，保存指定阶段后返回 | run_method / run_multidoc_mesh.py | extraction、relations、assembly、tag_tree 四个暂停点均有测试 |

修复模式采用原句证据答案，停用了没有原文依据的摘要回升改写。这是明确的适配，不是原论文原配置性能复现。

## 按阶段运行

沿用 README 中模型、向量缓存和本机配置的准备步骤，在本分支目录执行：

    python -B -m unittest discover -s tests -v
    python scripts/start_local_model.py --model 3b
    python scripts/run_multidoc_mesh.py --repair --stop-after relations

可选暂停点：extraction、relations、assembly、tag_tree、answer。
指定阶段完成后会保存 result.json、events.json 和 status.json，然后退出；status 标记 paused_at_stage。
再次运行到后续阶段时，仅复用完全匹配请求的真实缓存，不把缓存回放称为新推理。
新结果写入 runs/multidoc_mesh_repaired，不覆盖历史 runs/multidoc_mesh。

## 已发现并处理的运行阻塞

1. 首次完整尝试在标题达到 80 字符上限时被新检查拦截：11 次模型调用，约 200.265 秒。
2. 第二次尝试完成四篇抽取，但关系请求超过上下文预算：22 个模型调用步骤，其中 12 次新推理，约 254.047 秒。
3. 压缩 ID 及重复元数据后，完整流程成功。此前原始记录保留在检查包中。

## 尚未完成

1. 逐条核对四篇抽取是否漏掉干预、比较组、否定及可行性条件。
2. 核查两条新生成关系的原文依据，区分运行正确与内容正确。
3. 审查 184 条跨层候选的关系性质，不能根据边数增减判断质量。
4. 对比原始与修复模式的同资料同问题表现，检查是否整篇来源未被模型选择。
5. 校准标签阈值、检查更多独立问题。
6. 生成新图可视化并决定是否更新 Neo4j；当前未执行数据库写入。

以上工作分阶段执行，每阶段保存并汇报后等待用户确认。当前不继续推进。
