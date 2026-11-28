"""Read actual upstream prompt message lists without importing LangChain."""
import ast,hashlib,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
def upstream_chunk_prompts():
    path=P/"upstream/agentic_chunker.py";tree=ast.parse(path.read_text(encoding="utf-8"))
    result={}
    for cls in tree.body:
        if not isinstance(cls,ast.ClassDef) or cls.name!="AgenticChunker":continue
        for method in cls.body:
            if not isinstance(method,ast.FunctionDef):continue
            for node in ast.walk(method):
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=="from_messages":
                    result[method.name]={"messages":ast.literal_eval(node.args[0]),"line":node.lineno}
                    break
    return {"source":"upstream/agentic_chunker.py","sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"prompts":result,
      "not_included":"The remote wfh/proposal-indexing Hub prompt is not locally snapshotted; exact original proposition-transfer prompt still needs a verified snapshot."}
