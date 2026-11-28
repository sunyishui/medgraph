"""Create a publication copy; never copy credentials, models, environments or database."""
import hashlib,importlib.metadata,json,pathlib,re,shutil,subprocess,xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1]
O=pathlib.Path(r"D:\ChatGPT\Worktrees\medgraph-publish-20261128")
if O.exists() and any(O.iterdir()):raise ValueError("Publication directory already populated; inspect before reuse")
O.mkdir(parents=True,exist_ok=True)
copied=[];excluded=[]
def put(rel,data):
 q=O/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data);copied.append(rel)
def copyfile(f):
 rel=f.relative_to(P).as_posix()
 if ".git" in f.parts or "__pycache__" in f.parts or f.suffix in {".pyc",".pyo"}:return
 if f.name.startswith(".env") or f.name==".local_config.json":return
 put(rel,f.read_bytes())
for folder in ["repro","tests","docs","working"]:
 for f in (P/folder).rglob("*"):
  if f.is_file():copyfile(f)
for f in (P/"scripts").glob("*.py"):
 if f.name.startswith("_"):excluded.append(str(f.relative_to(P)));continue
 copyfile(f)
# Vendor original source, preserving license and headers; omit its git history and sample DB/data.
allowed={".py",".md",".rst",".txt",".yml",".yaml",".toml",".ini",".cfg",".sh"}
for f in (P/"upstream").rglob("*"):
 if f.is_file() and ".git" not in f.parts and "__pycache__" not in f.parts and "nanotest" not in f.relative_to(P/"upstream").parts:
  if f.suffix.lower() in allowed or f.name in {"LICENSE","Dockerfile",".gitignore"}:copyfile(f)
for name in ["Run-Debug.ps1","Run-MultiDoc-MeSH.ps1"]:copyfile(P/name)
for folder in ["data/multidoc_mesh","data/open_papers"]:
 for f in (P/folder).glob("*.json"):copyfile(f)
if (P/"data/method_manifest.json").exists():copyfile(P/"data/method_manifest.json")
# Include reproducible results and original model requests, not service logs or browser profile.
for folder in ["runs/multidoc_mesh","runs/native_upstream_3b","runs/offline_validation"]:
 if not (P/folder).exists():continue
 for f in (P/folder).rglob("*"):
  if f.is_file() and f.suffix.lower() in {".json",".txt",".md",".html",".png",".patch"}:
   if f.name in {"graph_ui_check.js","traceback.txt"}:continue
   copyfile(f)
# Make legacy helper project-root constants relocatable in the publication copy.
patched=[]
for f in (O/"scripts").glob("*.py"):
 s=f.read_text(encoding="utf-8")
 new=re.sub(r'P\s*=\s*pathlib\.Path\(r["\']D:\\ChatGPT\\Projects\\医疗\\MedGraphRAG复现["\']\)',
    'P=pathlib.Path(__file__).resolve().parents[1]',s)
 if new!=s:f.write_text(new,encoding="utf-8");patched.append(str(f.relative_to(O)))
deps=["openai","httpx","neo4j","fastembed","numpy","pydantic","tiktoken","requests","Pillow"]
(O/"requirements.txt").write_text("\n".join(x+"=="+importlib.metadata.version(x) for x in deps)+"\n",encoding="utf-8")
gitignore=""".venv/
venv/
__pycache__/
*.py[cod]
.local_config.json
.env
.env.*
!.env.example
cache/
models/
runtime/
*.gguf
*.onnx
*.part
*.assembling
*.log
*.pid
.DS_Store
runs/*process*.json
runs/active_model.json
upstream/.git/
"""
(O/".gitignore").write_text(gitignore,encoding="utf-8")
(O/".local_config.example.json").write_text(json.dumps({
 "llm_api_key":"REPLACE_WITH_YOUR_LOCAL_SERVICE_KEY","neo4j_uri":"bolt://127.0.0.1:7689",
 "neo4j_user":"neo4j","neo4j_password":"SET_YOUR_LOCAL_NEO4J_PASSWORD"},indent=2)+"\n",encoding="utf-8")
shutil.copy2(P/"README.md",O/"docs/LOCAL_RUN_REPORT.md")
shutil.copy2(P/"upstream/LICENSE",O/"working/LICENSE")
notice="""# Attribution and scope
Original repository: https://github.com/ImprintLab/Medical-Graph-RAG
Pinned upstream revision: d8040c7485ffbc74ef3cce07492beabb68ae150b
Author copyright and MIT license remain in upstream/LICENSE; bundled file headers remain intact.
working/creat_graph_with_description.py is a modified upstream file. See repro/prepare_working.py and stored patches.
repro/, scripts/, tests/ and the current interface contain supplementary implementation, not an original author release.
No blanket software license is asserted for new contributions by this upload.
Source papers, MeSH records and derived experiment outputs are not covered by the upstream software MIT license.
Respect original source attribution and data license conditions; paper sources include noncommercial and no-derivatives conditions.
Model weights, runtimes, embeddings model cache, database files, and local credentials are not distributed.
"""
(O/"THIRD_PARTY_NOTICES.md").write_text(notice,encoding="utf-8")
sources=json.loads((P/"runs/multidoc_mesh/sources.json").read_text(encoding="utf-8"))
lines=["# Data sources and attribution","",
 "Small research/teaching excerpts and experimental model outputs. These data are not newly licensed as software.",
 "Full paper XML is omitted; download scripts retrieve source materials from the original providers.",""]
for layer in ["top_documents","middle_documents"]:
 for d in sources[layer]:
  meta=d.get("source_metadata",{})
  authors=meta.get("authorString","")
  xml=P/"data/multidoc_mesh"/(d["id"]+".xml")
  if not authors and xml.exists():
   root=ET.parse(xml).getroot()
   authors="; ".join(" ".join("".join(n.itertext()).split()) for n in root.findall(".//article-meta/contrib-group/contrib/name"))
  lines += ["## "+d["id"]+" — "+d["title"],"Authors: "+authors,
   "DOI: "+str(d.get("doi","")),"Source: "+d["source_url"],
   "License notice: "+json.dumps(d.get("license",meta.get("license","See original article")),ensure_ascii=False),
   "Scope: "+d["scope"],""]
lines+=["## MeSH","National Library of Medicine — Medical Subject Headings.",
 "Official data and reuse terms: https://www.nlm.nih.gov/databases/download/mesh.html",
 "RDF documentation: https://hhs.github.io/meshrdf/","Downloaded descriptor/concept JSON snapshots and their source URIs are retained in data/multidoc_mesh.",""]
(O/"DATA_SOURCES.md").write_text("\n".join(lines),encoding="utf-8")
# Exact local secret scan (without printing values) plus common token forms.
cfg=json.loads((P/".local_config.json").read_text(encoding="utf-8"))
secrets=[v for k,v in cfg.items() if isinstance(v,str) and len(v)>=10 and any(x in k.lower() for x in ["password","key","token"])]
patterns=[re.compile(r'(?<![A-Za-z0-9])(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,})')]
findings=[]
for f in O.rglob("*"):
 if not f.is_file() or f.suffix.lower()==".png":continue
 try:s=f.read_text(encoding="utf-8-sig")
 except UnicodeError:continue
 if any(secret in s for secret in secrets):findings.append((str(f.relative_to(O)),"exact local secret"))
 for pattern in patterns:
  if pattern.search(s):findings.append((str(f.relative_to(O)),"token-shaped string"))
if findings:
 print(json.dumps({"scan_findings":findings},ensure_ascii=False));raise ValueError("Review publication findings before upload")
manifest={"source_project":"MedGraphRAG small-scale MeSH adaptation","upstream_revision":"d8040c7485ffbc74ef3cce07492beabb68ae150b",
 "excluded_categories":["credentials","model weights","runtime","database","environment","cache","transient self-edit scripts","full-paper XML"],
 "transient_scripts_omitted":excluded,"portable_root_changes":patched,
 "files":{str(f.relative_to(O)).replace("\\","/"):{"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
    for f in O.rglob("*") if f.is_file()}}
(O/"PUBLICATION_MANIFEST.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"directory":str(O),"files":len(manifest["files"]),"size_MB":round(sum(v["bytes"] for v in manifest["files"].values())/2**20,2),
 "secret_scan":"passed","portable_helpers":patched},ensure_ascii=False))
