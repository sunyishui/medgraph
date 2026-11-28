"""Offline checks of pinned upstream functions. No LLM or database execution."""
import ast, asyncio, contextlib, hashlib, io, json, os, pathlib, re, subprocess, sys
from typing import List
ROOT = pathlib.Path(__file__).resolve().parents[1]
UP = ROOT / "upstream"
OUT = ROOT / "runs" / "offline_validation"
OUT.mkdir(parents=True, exist_ok=True)
os.environ["TIKTOKEN_CACHE_DIR"] = str(ROOT / "cache" / "tiktoken")
import tiktoken

def function_namespace(filename, names, dependencies, transform=None):
    source = (UP / filename).read_text(encoding="utf-8")
    if transform:
        source = transform(source)
    tree = ast.parse(source)
    selected = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    if len(selected) != len(names):
        raise ValueError("Missing upstream function")
    ns = dict(dependencies)
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(UP / filename), "exec"), ns)
    return ns

checks = []
def record(name, observation, expectation, issue):
    checks.append(dict(name=name, observation=observation, expectation=expectation, upstream_issue_reproduced=issue))

# Execute the original function with a real tokenizer.
chunk = function_namespace("summerize.py", ["split_into_chunks"], {"tiktoken":tiktoken})["split_into_chunks"]
text = "Patient has no fever. Blood pressure is 120/80 mmHg."
actual = chunk(text, 12)
record("summary_chunk_text_preservation", actual, text, "".join(actual) != text)
encoding = tiktoken.encoding_for_model("gpt-4-1106-preview")
ids = encoding.encode(text)
fixed_chunks = [encoding.decode(ids[i:i+12]) for i in range(0,len(ids),12)]
assert "".join(fixed_chunks) == text
record("candidate_decoder_fix", fixed_chunks, "Concatenation preserves input", False)

# Run actual entity extractor function with an explicit synthetic model-response fixture.
prompts = {}
exec(compile(ast.parse((UP/"nano_graphrag"/"prompt.py").read_text(encoding="utf-8")), "upstream_prompt", "exec"), prompts)
fixture = '("entity"<|>ASPIRIN<|>MEDICATION<|>A medication mentioned in the source)##("entity"<|>PAIN<|>SYMPTOM<|>A symptom mentioned in the source)##("relationship"<|>ASPIRIN<|>PAIN<|>Aspirin treats pain<|>8)<|COMPLETE|>'
captured = {}
async def fake_complete(**kwargs):
    captured.update(kwargs)
    return fixture
deps = {"List":List, "re":re, "PROMPTS":prompts["PROMPTS"], "openai_complete_if_cache":fake_complete}
names = ["clean_str","extract_entities_with_description"]
ns = function_namespace("creat_graph_with_description.py", names, deps)
with contextlib.redirect_stdout(io.StringIO()):
    entities, relationships = asyncio.run(ns["extract_entities_with_description"]("A"*3000 + "TAIL_EVIDENCE_SENTINEL"))
record("extractor_input_tail", "TAIL_EVIDENCE_SENTINEL" in captured["prompt"], "All input evidence retained or explicit chunking", "TAIL_EVIDENCE_SENTINEL" not in captured["prompt"])
record("last_relationship_record", {"entities":len(entities),"relationships":len(relationships)}, {"entities":2,"relationships":1}, len(relationships)!=1)

def parser_fix(source):
    old = "        if not record or completion_delimiter in record:\n            continue"
    new = "        record = record.replace(completion_delimiter, '').strip()\n        if not record:\n            continue"
    if old not in source:
        raise ValueError("Pinned parser source changed")
    return source.replace(old,new,1)
fixed = function_namespace("creat_graph_with_description.py", names, deps, parser_fix)
with contextlib.redirect_stdout(io.StringIO()):
    fixed_entities, fixed_relationships = asyncio.run(fixed["extract_entities_with_description"]("Aspirin treats pain."))
assert len(fixed_entities)==2 and len(fixed_relationships)==1
record("candidate_terminal_marker_fix", {"entities":len(fixed_entities),"relationships":len(fixed_relationships)}, "2 entities and 1 relationship", False)

# Upstream summary selection with explicitly stubbed database and model.
comparisons = []
class SummaryDB:
    def query(self, query):
        return [{"s.content":["first graph summary","SECOND_GRAPH_SUMMARY"],"s.gid":"graph-1"}]
def compare(system,user):
    comparisons.append(user)
    return "similar"
ns = function_namespace("retrieve.py", ["seq_ret"], {
    "sys_p":"Compare summaries", "call_llm":compare,
    "find_index_of_largest":lambda values:max(range(len(values)),key=values.__getitem__)})
chosen = ns["seq_ret"](SummaryDB(), ["first query summary","SECOND_QUERY_SUMMARY"])
record("summary_selection_coverage", comparisons, "Account for every summary segment", not any("SECOND_" in c for c in comparisons))

class CaptureDB:
    def __init__(self): self.calls=[]
    def query(self,query,params=None): self.calls.append((query,params)); return []
db=CaptureDB()
link = function_namespace("utils.py",["ref_link"],{})["ref_link"]
link(db,"bottom-id","middle-id")
record("reference_edge_direction", {"cypher":"MERGE (m)-[:REFERENCE]->(n)","parameters":db.calls[0][1]}, "middle-id -> bottom-id", False)

files = ["summerize.py","retrieve.py","utils.py","creat_graph_with_description.py","three_layer_import.py","run.py"]
hashes={f:hashlib.sha256((UP/f).read_bytes()).hexdigest() for f in files}
commit=subprocess.run(["git","-C",str(UP),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()
dirty=subprocess.run(["git","-C",str(UP),"status","--porcelain"],capture_output=True,text=True,check=True).stdout
assert commit=="d8040c7485ffbc74ef3cce07492beabb68ae150b"
assert not dirty, "Upstream tree was modified"
report={
 "scope":"Original function bodies selected by AST; real tiktoken; synthetic response and stubbed database. Not scientific reproduction or live graph construction.",
 "commit":commit,"python":sys.version,"tokenizer":"tiktoken 0.8.0",
 "upstream_modified":False,"checks":checks,"source_sha256":hashes,
 "blockers":["No configured LLM/embedding service","No running Neo4j","No licensed original three-layer corpus"],
 "candidate_fixes":"Only executed in-memory for decoder and terminal marker; upstream untouched."
}
(OUT/"results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(OUT/"synthetic_graph_fixture.json").write_text(json.dumps({
 "kind":"synthetic parser fixture, not LLM extraction",
 "input":"Aspirin treats pain.","raw_model_response_fixture":fixture,
 "upstream_output":{"entities":entities,"relationships":relationships},
 "candidate_parser_output":{"entities":fixed_entities,"relationships":fixed_relationships}
},ensure_ascii=False,indent=2),encoding="utf-8")
summary="""# 第一轮本地验证
这是官方函数的离线行为检查，不是论文结果复现，也没有执行真实大模型抽取或 Neo4j 建图。
上游版本：d8040c7485ffbc74ef3cce07492beabb68ae150b；上游文件未修改。

已执行：
- 使用真实 tiktoken 分词器检查原摘要分块函数，确认解码后额外插入字符间空格。
- 使用明确标注的固定模型输出检查原实体/关系解析器，确认末尾完成标记导致最后一条关系被丢弃。
- 检查原抽取函数传给模型的提示词，确认每块超过 3000 字符的尾部证据未传入。
- 检查原摘要选图函数，确认只比较列表第一段摘要。
- 检查原跨层函数产生的查询和参数，确认实际方向是第二个图指向第一个图。
- 在内存中验证解码修正和末尾标记修正。两处修正未写入上游代码。

输出：
- results.json：逐项实际结果、源文件散列和检查边界。
- synthetic_graph_fixture.json：固定输出的实体与关系解析前后对照，不能用于评价抽取准确率。

下一步真实建图需要：
1. 确定大模型和向量服务，先估计小样本调用成本。
2. 配置 Neo4j 及 APOC/GDS，使用独立空数据库。
3. 确定可用文档和数据权限；UMLS/MIMIC 原始条件未满足时明确记录。
在以上条件准备好前暂停真实建图；不使用固定输出冒充真实抽取。

复跑：在项目目录执行 .venv\\Scripts\\python.exe scripts\\offline_validation.py
"""
(OUT/"阅读说明.md").write_text(summary,encoding="utf-8")
print(json.dumps({"checks":len(checks),"upstream_issues_reproduced":sum(c["upstream_issue_reproduced"] for c in checks),"upstream_clean":not dirty,"output":str(OUT)},ensure_ascii=False))

