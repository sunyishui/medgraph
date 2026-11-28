import hashlib,json,pathlib,shutil,subprocess,sys,datetime
B=pathlib.Path(r"D:\ChatGPT\Projects\医疗\MedGraphRAG复现")
L=pathlib.Path(r"D:\ChatGPT\Projects\医疗\MedGraphRAG故障定位_20261128")
if (L/"baseline_manifest.json").exists():raise SystemExit("Snapshot already exists; do not refreeze baseline")
L.mkdir(parents=True,exist_ok=True)
files=[]
for folder in ["repro","working","upstream","data/multidoc_mesh","runs/multidoc_mesh"]:
 for f in (B/folder).rglob("*"):
  if not f.is_file() or ".git" in f.parts or "__pycache__" in f.parts:continue
  if f.suffix.lower() in {".pyc",".gguf",".onnx"}:continue
  files.append(f)
for name in ["scripts/run_multidoc_mesh.py","scripts/fetch_multidoc_mesh.py","README.md"]:
 files.append(B/name)
records={}
for f in files:
 rel=f.relative_to(B);dest=L/"baseline"/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest)
 records[rel.as_posix()]={"sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"bytes":f.stat().st_size}
paper=pathlib.Path(r"D:\ChatGPT\Projects\医疗\MedGraphRAG复现审计\review\paper_text.txt")
shutil.copy2(paper,L/"baseline/paper_text.txt")
for folder in ["scripts","results","traces","reports","model_calls","runtime_logs"]:(L/folder).mkdir(exist_ok=True)
(L/"baseline_manifest.json").write_text(json.dumps({"created":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "source":str(B),"files":records,"secrets_copied":False},ensure_ascii=False,indent=2),encoding="utf-8")
(L/"实验设计.md").write_text("""# 故障定位与最小对照实验预登记
基线源码、数据、事件、模型缓存及答案只复制，不覆盖。后续报告均来自这个快照。
优先：家庭运动首次丢失、限时进食路径遗漏、来源编号首次错误。
固定已存在的Qwen2.5-3B Q4_K_M、seed42、temperature0.1、repeat_penalty1.15。运行环境变化单独记录。
离线实验：相同实体向量和原图，比较1路径、2路径和全上层图；遍历阈值，不重新建图。
标签树：构造明确标注的结构测试；增加绝对阈值只改变合并判据，不声称性能变好。
实际模型实验：原文代替命题文本；命题字符上限240改600；按原提示改变单因素，记录实际finish_reason及耗时。
来源实验：先追踪图上下文、分批笔记、初答与回升。校验真实ID与可用来源；存在ID不等于证据支持。
小规模知识覆盖指标仅针对预先定义的家庭运动、TRE等探针，不代表完整医学知识召回率。文本提及与正确医学结论分开。
单次运行不支持统计显著性；缓存基线耗时与新运行墙钟时间不直接作速度比较。
语义关联人工标注仅为研究者筛查，注明规则和待专业复核；不当医学金标准。
""",encoding="utf-8")
print("Snapshot saved",str(L),"files",len(records))
