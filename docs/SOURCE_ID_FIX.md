# 来源引用链：单项定位与最小修正

本轮基于旧提交 `2dc7f8f17745b90867b84cb649141b019be307df`。只修改回答及回升的来源传递和校验，不改抽取、跨层匹配、标签树或单路径检索。主分支和原历史实验保持原样。

## 首次失效位置

原记录：`experiments/diagnosis_20261128/traces/source_identifier_chain.json`。

|记录|输入来源|输出|定位|
|---|---|---|---|
|42|10个唯一source_id，计入该批节点及附带关系|笔记没有保留来源ID|首次来源传递丢失|
|43|23个唯一source_id，计入该批节点及附带关系|笔记没有保留来源ID|同类错误|
|44|只收到自由文本笔记|生成001和002|没有程序映射，均非法|
|45|上一回答带001/002|继续沿用|回升未拦截|

这里的唯一来源数不是节点数，也不是文献数量：包含PMC与MeSH来源，且旧分批程序向每批附带相同关系集合。没有把笔记来源丢失归因于模型大小。

## 修改范围

- `repro/bounded_local_backend.py`：只替换answer，增加对应refine覆盖；前面的模型调用、schema、抽取和关系生成方法保持原代码。
- `repro/source_bound_answer.py`：沿用原图渲染、分批阈值、节点顺序及分批→初答流程。分批笔记由自由文本改为claims[{text,source_ids}]。
- 模型输出source_ids受schema枚举约束，程序再次检查。缺失来源、未检索到的来源和正文内自行添加的引用标签均拒绝，记录原始输出和允许集合。
- 初答只能引用笔记已携带的来源；回升继续携带来源绑定笔记并检查。最终引用由程序渲染，不猜测001/002对应哪篇文献。
- `scripts/check_source_answer.py`固定旧检索context和旧标签路径，仅复测回答与回升；新目录独占创建，避免覆盖历史结果。

这属于本地短上下文适配中的来源管理修正，并非论文算法替换。原论文要求来源可追踪，但没有公布本地分批JSON协议。没有把这套协议声称为作者原提示。

## 实际验证

17项检查通过，0失败、0错误：包含3项原有schema分派检查、14项新增来源协议/回归检查。通过真实BoundedLocalBackend.answer/refine回调测试接线，模型输出由明确标注的协议fixture提供。历史真实42–45记录独立重放，结果保留在本目录对应实验中。

没有新增模型推理，没有验证新答案质量，没有完成真实LLM的初答及回升复测。当前执行器缺少原模型服务和依赖，不将模拟输出冒充真实结果。此前提到的96项测试属于另一批未提交的广范围修正，不计入本次单项修正结果。

## 复现命令

```powershell
python -m unittest discover -s tests -p test_source_bound_answer.py -v
python -m unittest discover -s tests -p test_bounded_protocol.py -v
python scripts/check_source_answer.py --output runs/source_fix_replay01
python scripts/check_source_answer.py --live --output runs/source_fix_live01
```

--live需要原OpenAI兼容本地服务、Qwen权重、Embedding缓存及原.local_config.json；这些文件不提交。

## 验收边界及副作用

ID存在、来源包含某概念、来源支持具体主张是三个层次。本次仅完成传递与集合校验；合法来源仍可能不支持对应主张，测试特意保留这个反例。每个主张的具体原文支持性仍需另核。

JSON及重复携带笔记会增加token开销，原250/600/700输出预算及旧分批阈值未调整；可能发生截断、生成失败或上下文超限，必须用真实模型复测。没有以重新放大预算或换检索算法掩盖问题。自由文本中方括号被协议禁止，因为引用只能由程序渲染；这可能拒绝一些本来无害的括号表达，属于格式限制。

未通过本次引用修正给家庭运动、TRE或老师指出的其他异常结案。
