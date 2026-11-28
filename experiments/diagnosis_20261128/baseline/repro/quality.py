"""Deterministic rejection of structurally invalid/self-disavowed model edges.
This does NOT establish clinical correctness or entailment.
"""
def audit_graph(graph):
    names={n["name"] for n in graph["nodes"]};problems=[]
    markers=["not supported","not explicitly supported","not provide information"]
    for i,edge in enumerate(graph["edges"]):
        if edge["source"] not in names or edge["target"] not in names:
            problems.append({"edge":i,"reason":"Endpoint absent from graph"})
        if any(m in (edge.get("context") or "").lower() for m in markers):
            problems.append({"edge":i,"reason":"Model description explicitly disavows source support"})
    return {"status":"failed" if problems or not graph["edges"] else "requires_manual_review",
      "problems":problems,"scope":"Structural checks and explicit self-disavowal only; passing is not semantic validation"}
