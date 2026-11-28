import hashlib,json,pathlib
O=pathlib.Path(r"D:\ChatGPT\Worktrees\medgraph-publish-20261128")
bad=[]
for f in O.rglob("*"):
 if f.is_file() and any(0xD800<=ord(c)<=0xDFFF for c in str(f)):
  if f.stat().st_size!=0:raise ValueError("Unexpected nonempty invalid-name file")
  if O.resolve() not in f.resolve().parents:raise ValueError("Outside publication copy")
  bad.append(ascii(str(f.relative_to(O))));f.unlink()
manifest={"upstream_repository":"https://github.com/ImprintLab/Medical-Graph-RAG",
 "upstream_revision":"d8040c7485ffbc74ef3cce07492beabb68ae150b",
 "excluded_categories":["local config and credentials","weights","runtimes","caches","environment","database","transient editing scripts","full-paper XML"],
 "empty_invalid_filename_export_artifacts_omitted":bad,
 "files":{f.relative_to(O).as_posix():{"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
   for f in O.rglob("*") if f.is_file() and ".git" not in f.parts and f.name!="PUBLICATION_MANIFEST.json"}}
(O/"PUBLICATION_MANIFEST.json").write_text(json.dumps(manifest,ensure_ascii=True,indent=2),encoding="utf-8")
print("Publication files:",len(manifest["files"]),"bytes:",sum(v["bytes"] for v in manifest["files"].values()))
