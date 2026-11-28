"""Explicit original function loading; external dependencies supplied by adapters."""
import ast,hashlib,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load_functions(relative,names,dependencies,tree_name="upstream"):
    if tree_name not in {"upstream","working"}:raise ValueError("Unknown source tree")
    base=(ROOT/tree_name).resolve();path=(base/relative).resolve()
    if base not in path.parents:raise ValueError("Outside source checkout")
    tree=ast.parse(path.read_text(encoding="utf-8"))
    selected=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in names]
    if len(selected)!=len(names):raise ValueError("Missing upstream function")
    ns=dict(dependencies);exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),"exec"),ns)
    return ns,{"tree":tree_name,"source":relative,"functions":names,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"loading":"Original function bodies; dependency injection avoids unrelated framework backend imports."}
