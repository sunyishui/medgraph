"""Extractive answers with source IDs assigned by code, never by a model.

Matching source text establishes provenance, not clinical entailment or relevance.
The selector can still omit relevant evidence; all candidates and decisions are
returned in an audit trail. This is an explicit alternative answer mode.
"""
import hashlib
import json
import re


def source_evidence(context):
    """Use only original paragraphs attached to retrieved top/middle nodes."""
    data=json.loads(context) if isinstance(context,str) else context
    by_id={}
    for node in data["nodes"]:
        if node.get("layer")=="bottom":continue
        source_id=node.get("source_id")
        paragraphs=node.get("source_paragraphs",[])
        if not paragraphs and node.get("source_text"):
            paragraphs=[{"text":node["source_text"]}]
        for paragraph in paragraphs:
            text=paragraph.get("text","")
            if not source_id or not text.strip():continue
            # Keep exact sentence text and offsets, including the final fragment.
            boundaries=[0]+[m.end() for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z])",text)]+[len(text)]
            for start,end in zip(boundaries,boundaries[1:]):
                raw=text[start:end]
                leading=len(raw)-len(raw.lstrip())
                quote=raw.strip()
                if not quote:continue
                eid="E"+hashlib.sha256((source_id+"\0"+quote).encode("utf-8")).hexdigest()[:20]
                record={"evidence_id":eid,"source_id":source_id,"quote":quote,
                        "paragraph_start":paragraph.get("start"),
                        "start_in_paragraph":start+leading,"end_in_paragraph":start+leading+len(quote)}
                if eid in by_id and by_id[eid]["quote"]!=quote:
                    raise ValueError("Conflicting evidence identity")
                by_id.setdefault(eid,record)
    return sorted(by_id.values(),key=lambda r:(r["source_id"],r["evidence_id"]))


def select_evidence(question,evidence,select,token_count,*,input_budget=1600):
    """Process every candidate, by source, without truncation or cross-source IDs."""
    if not question.strip():raise ValueError("Empty question")
    if type(input_budget) is not int or input_budget<1:raise ValueError("Positive input budget required")
    groups={}
    for item in evidence:groups.setdefault(item["source_id"],[]).append(item)
    decisions=[];selected=[]
    for source_id,items in sorted(groups.items()):
        batches=[];batch=[]
        for item in items:
            candidate=batch+[item]
            size=token_count(json.dumps({"question":question,"evidence":candidate},ensure_ascii=False))
            if size>input_budget and batch:
                batches.append(batch);batch=[item]
            elif size>input_budget:
                raise ValueError("One source sentence exceeds evidence budget; no silent truncation")
            else:batch=candidate
            if token_count(json.dumps({"question":question,"evidence":batch},ensure_ascii=False))>input_budget:
                raise ValueError("One source sentence exceeds evidence budget; no silent truncation")
        if batch:batches.append(batch)
        for batch in batches:
            ids=[e["evidence_id"] for e in batch]
            result=select(question,batch)
            if not isinstance(result,list) or any(not isinstance(x,str) or x not in ids for x in result):
                raise ValueError("Selector returned an unknown or cross-source evidence ID")
            if len(result)!=len(set(result)):raise ValueError("Duplicate selected evidence ID")
            chosen=set(result)
            selected.extend(e for e in batch if e["evidence_id"] in chosen)
            decisions.append({"source_id":source_id,"candidate_ids":ids,"selected_ids":result,
                              "status":"selected" if result else "no_evidence_selected"})
    return {"selected":selected,"decisions":decisions,"candidate_count":len(evidence),
            "processed_count":sum(len(d["candidate_ids"]) for d in decisions),
            "semantic_completeness_verified":False}


def render_evidence(selected):
    if not selected:return "No relevant evidence was selected from the retrieved original source excerpts."
    return "\n".join("- "+item["quote"]+" ["+item["source_id"]+"]" for item in selected)


def grounded_answer(question,context,select,token_count,*,input_budget=1600):
    candidates=source_evidence(context)
    if not candidates:raise ValueError("Original source evidence missing; rebuild the graph with source paragraphs")
    audit=select_evidence(question,candidates,select,token_count,input_budget=input_budget)
    audit["candidates"]=candidates
    selected_sources={item["source_id"] for item in audit["selected"]}
    answer_evidence=[item for item in candidates if item["source_id"] in selected_sources]
    selected_ids={item["evidence_id"] for item in audit["selected"]}
    audit["answer_evidence"]=answer_evidence
    audit["context_added_ids"]=[item["evidence_id"] for item in answer_evidence if item["evidence_id"] not in selected_ids]
    audit["answer_policy"]="complete_original_excerpt_for_each_selected_source"
    # Model selection may omit a negation, comparator, or feasibility qualifier.
    # Keep all supplied context of each selected source rather than invent a
    # keyword-based entailment check. Sources with no selection stay explicit
    # in the audit; corpus-wide completeness is still not established.
    return render_evidence(answer_evidence),audit
