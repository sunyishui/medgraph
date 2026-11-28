import csv,json,pathlib,re
from common import L,B,load,save
def read(path):return json.loads((L/path).read_text(encoding="utf-8"))
def put(path,s):(L/path).write_text(s,encoding="utf-8")
def table(headers,rows):
 def c(x):return str(x).replace("|"," / ").replace("\n"," ")
 return "| "+" | ".join(headers)+" |\n| "+" | ".join(["---"]*len(headers))+" |\n"+"\n".join("| "+" | ".join(c(x) for x in r)+" |" for r in rows)+"\n"
parsed=read("results/new_extraction_parser_replay.json")
live=read("results/live_retrieval_source_experiments.json")["rows"]
calls=read("results/live_call_inventory.json")
source=read("results/source_refinement_experiment.json")["rows"]
probe_rows=[]
for r in parsed:
 call=read("model_calls/"+r["condition"]+".json")
 probe_rows.append([r["condition"],r["parsed_entity_count"],r["home_exercise_name_probe"],
    r["home_exercise_any_entity_field_probe"],len(r["invalid_relationship_endpoints"]),round(call["seconds"],2)])
md="""# 实际对照实验结果

## 指标定义和控制条件
- 三探针覆盖：DASH、显式家庭运动、TRE的文字提及数/3，不是医学事实准确率。
- 上层实体覆盖：送入上下文的上层实体数/8。
- ID合法率：引用ID属于该组可用来源表的比例，不是引用内容支持率。
- 新检索组使用同一节点证据渲染器、2200 token上限、650输出token上限；相同问题、模型、seed42、temperature0.1。
- 新渲染器不同于历史分批笔记，历史→新回答的变化不能全归因一个政策开关。
- 只有两张上层图，双路径=全上层，后者复用同一结果，不额外计算一遍充当独立证据。
- 单案例、单seed，无显著性检验。实际时长受前缀缓存、热身、输出长度影响，只作描述。

## A. 实体抽取：原始方案及新条件
历史原始Chunk方案是3实体，家庭运动在名称和描述都无；调用当时正常stop。
"""+table(["新条件","解析实体数","名称显式home exercise","实体字段显式home exercise","坏端点数","新推理秒"],probe_rows)+"""
命题240→600仅恢复前端信息；后续原抽取器没有自动恢复目标实体。提示保留组用D+Ex group描述表达家庭运动；实体预算10产生更多概念但未单独区分D+Ex组。表中的字面探针不能代替语义审核。

## B. 检索与来源约束
"""+table(["条件","政策","来源enum","上下文token估计","DASH","家庭运动","TRE","三探针覆盖","ID合法率","秒"],[
 [r["condition"],r["retrieval_policy"],r["source_enum_constraint"],r["actual_context_tokens_estimate"],
 r.get("DASH"),r.get("home_exercise"),r.get("TRE"),f'{r.get("probe_coverage",0):.1%}',
 f'{r.get("valid_source_identifier_ratio",0):.1%}',round(r["new_model_seconds"],2)] for r in live])+"""
双路径能使TRE进入答案，却漏DASH，总探针覆盖仍1/3。不能挑一个知识点改善就说整体提升。
双路径自由ID含N7，enum后合法率100%；单路径自由和enum都100%，没有额外观察增益。
C3的TRE句仍挂了不含TRE的另一文献片段，来源ID约束没有解决错误归因。

## C. 修订后来源保留
"""+table(["条件","enum","ID合法率","秒"],[[r["condition"],r["enforced_source_ids"],f'{r.get("valid_source_identifier_ratio",0):.1%}',round(r["seconds"],2)] for r in source])+"""
两组均保持100%；只验证ID值，并未建立每句主张的医学支持金标准。

## D. 跨层阈值及Embedding输入
"""+table(["阈值","名称+类型+描述边数","仅名称边数"],[
 [r["threshold"],r["name_type_context_links"],r["name_only_links"]] for r in read("results/embedding_input_ablation.json")])+"""
完整0.5到0.9阈值结果见threshold_sweep.json。全部161关联见CSV。只做同一BGE的输入字段消融，没有换Embedding模型。
8例筛查是本助手非专家、非随机判断，不给出全图临床精度。词面等价筛选也会漏有效同义和相关知识。

## E. 标签结构
"""+table(["构造相似度","原规则根数","加0.5下限根数"],[
 [r["pair_cosine"],r["baseline_roots"],r["floor_0_5_roots"]] for r in read("results/tag_tree_structural_tests.json")["floor_tests"]])+"""
结构测试只说明代码行为。真实两图下限0.7/0.9会取消合并，但仍选第一图，因此未证明能修复本例TRE召回。

## F. 运行清单
实际模型请求"""+str(len(calls))+"次，均正常stop；记录推理墙钟累计"+str(round(sum(r["seconds"] for r in calls),2))+"""秒。不是速度基准。
每条请求含输入、schema、随机条件、token usage、响应和耗时，见model_calls及live_call_inventory.json。
"""
put("reports/03_对照实验结果.md",md)
before="# 修复前后实际输出\n\n以下引用来自真实模型记录，不手工补全或美化。\n\n## 命题字符上限\n\n原第三命题（240字符）：\n\n> "+read("traces/PMC6031728_complete_chain.json")["chunk"]["propositions"][-1]+"\n\n600上限后的第三命题（325字符）：\n\n> "+read("results/proposition_limit_experiment.json")["cap600"]["propositions"][-1]+"\n\n"
for r in parsed:
 if r["condition"]=="E1_raw_prompt_intervention_focus":
  e=next(e for e in r["entities"] if e["entity_name"]=="D+EX GROUP")
  before+="## 干预保留提示后的实际组实体\n\n"+table(["字段","实际值"],e.items())+"\n注意：同一输出还有其它语义变化，不能据此声称整个抽取正确。\n\n"
for name in ["C0_single_free_ids","C1_dual_free_ids","C2_single_bound_ids","C3_dual_bound_ids","C0_single_free_ids_refined","C2_single_bound_ids_refined"]:
 before+="## "+name+"\n\n"+(L/"results"/(name+"_answer.txt")).read_text(encoding="utf-8")+"\n\n"
before+="## 历史最终回答：错误ID未作事后映射\n\n"+load("runs/multidoc_mesh/result.json")["result"]["response"]+"\n"
put("reports/04_修复前后实际输出.md",before)
commands="""# 独立脚本、命令与修改记录

原项目与快照347个文件经SHA256一致性验证，无覆盖；新实验全部在当前目录。

## 执行
在此实验目录，使用已有Python环境：

    D:\\ChatGPT\\Projects\\医疗\\MedGraphRAG复现\\.venv\\Scripts\\python.exe -B scripts/run_all.py --live

只重建离线追踪及报告：

    D:\\ChatGPT\\Projects\\医疗\\MedGraphRAG复现\\.venv\\Scripts\\python.exe -B scripts/run_all.py

已完成的模型响应按条件名和完整request精确校验后重放，不再推理。更改参数需更换条件名；旧耗时不当作重放耗时。离线Embedding使用原有BGE缓存，不下载。

## 单项脚本
- freeze_baseline.py：只做一次的不可覆盖基线快照。
- offline_trace.py：完整链路、全部关联、长度异常及标签结构测试。
- offline_controls.py：固定图检索政策、阈值、Embedding字段和标签下限实验。
- run_extraction_experiments.py：原文抽取、命题上限实验。
- run_extra_extraction_experiments.py：干预提示和实体预算实验。
- run_retrieval_source_experiments.py：同预算检索政策和来源约束四组生成。
- run_source_refinement_experiment.py：上行来源保留。
- replay_and_audit_new_outputs.py：真实响应经原解析器重放、引用概念对齐和异常字符检查。
- verify_experiments.py：基线、解析字段和实际调用核验。
- build_reports.py：从结果生成表格和实际输出对照，静态分析报告作为已核对研究笔记保留。

## 修改仅在实验副本生效
1. 复制schema改命题maxLength 240→600。
2. 同抽取提示替换input_text为原文。
3. 只增加保留各干预/组别/实施场景指令。
4. 只同步将实体数量预算schema及提示5→10。
5. 同冻结图选一个、两个、全部上层检索视图。
6. 新生成统一格式，仅改变source_ids是否enum真实ID。
7. 标签floor实验只替换threshold语句为max(原动态值,floor)。
8. Embedding输入消融只改字段，仍为同一模型。
所有请求与生成结果独立存储；未把修复写回原项目。

## 未执行/仍不确定
未做独立专家全图标注、第二Embedding对比、换70B模型、多seed统计检验；未宣称论文指标复现或医学准确。
静态笔记中的判断限于现有输入，不应替代真实临床证据。科研建议是待检验问题，不是已完成的新方法。
"""
put("reports/06_修改记录与命令.md",commands)
# Code navigation with exact frozen AST lines.
loc=read("results/code_locations.json");navigation=[]
for path,fn in [("repro/bounded_local_backend.py","object"),("repro/bounded_local_backend.py","extract"),
 ("repro/document_chunking.py","run"),("repro/graph_assembly.py","assemble_three_layers"),
 ("repro/tag_tree.py","similarity"),("repro/tag_tree.py","build"),("repro/tag_tree.py","route"),("repro/tag_tree.py","refine"),
 ("repro/retrieval_pipeline.py","retrieve_and_answer"),("repro/cross_layer.py","reference_candidates"),
 ("upstream/utils.py","ref_link"),("upstream/retrieve.py","seq_ret")]:
 n=loc[path][fn];navigation.append([fn,"["+path+"]("+str((B/path).as_posix())+":"+str(n)+")",n])
put("reports/07_代码与证据导航.md","# 冻结代码与证据导航\n\n"+table(["函数","冻结文件","行号"],navigation)+"""
## 中间记录
- traces/PMC6031728_complete_chain.json：原文、命题、Chunk、提示、原JSON、解析、图。
- traces/PMC11181626_complete_chain.json：另一上层同样完整链。
- traces/retrieval_full_trace.json：基线选图、排名、邻域、上下文、初答及修订。
- traces/source_identifier_chain.json：每次分批/综合/修订请求与原始响应。
- traces/retrieval_single_path.json、retrieval_dual_path.json、retrieval_all_upper.json：同图政策对照。
- traces/non_english_character_provenance.json：异常字符出现在哪个原始响应。
- baseline/runs/multidoc_mesh/events.json：完整原始事件。
- model_calls/：本轮11次新请求原始记录。

事件索引均从0开始。JSON中保留引用原文及全部prompt，不需要相信报告文字而不看原始记录。
""")
with (L/"results/combined_experiment_table.csv").open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.writer(f);w.writerow(["实验","条件","指标","结果","限制"])
 for r in probe_rows:w.writerow(["抽取",r[0],"实体数/字段家庭运动/坏端点/秒",str([r[1],r[3],r[4],r[5]]),"字面探针，不是医学准确率"])
 for r in live:w.writerow(["检索与来源",r["condition"],"DASH/TRE/探针覆盖/ID合法率/秒",str([r.get("DASH"),r.get("TRE"),r.get("probe_coverage"),r.get("valid_source_identifier_ratio"),r["new_model_seconds"]]),"单seed、共同渲染器"])
 for r in read("results/threshold_sweep.json"):w.writerow(["阈值",str(r["threshold"])+" "+r["source_layer"],"候选边",r["retained_links"],"未计算医学准确率"])
# Preserve static manual matrix also as machine-readable table.
text=(L/"reports/02_原论文_代码_适配差异表.md").read_text(encoding="utf-8")
with (L/"results/method_differences.csv").open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.writer(f)
 for line in text.splitlines():
  if line.startswith("|") and "---" not in line:w.writerow([v.strip() for v in line.strip("|").split("|")])
index="""# MedGraphRAG 故障定位：先读这里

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
"""
put("README_先读.md",index)
print("Generated reports, result CSVs and navigation")
