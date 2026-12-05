"""Source-ID transport and membership checks; NOT a claim entailment verifier."""
import json,re

class InvalidCitation(ValueError):
    pass

def source_ids_in(value):
    """Only collect explicit provenance fields; do not infer IDs from prose."""
    found=set()
    if isinstance(value,dict):
        for key,item in value.items():
            if key=="source_id" and isinstance(item,str) and item.strip():found.add(item)
            else:found.update(source_ids_in(item))
    elif isinstance(value,list):
        for item in value:found.update(source_ids_in(item))
    return found

def claims_schema(allowed):
    if not allowed:raise InvalidCitation("No source identifiers in supplied evidence")
    claim={"type":"object","properties":{"text":{"type":"string","minLength":1},
        "source_ids":{"type":"array","items":{"type":"string","enum":sorted(allowed)},"minItems":1}},
        "required":["text","source_ids"],"additionalProperties":False}
    return {"type":"object","properties":{"claims":{"type":"array","items":claim}},
        "required":["claims"],"additionalProperties":False}

def validate_claims(raw,allowed):
    data=json.loads(raw) if isinstance(raw,str) else raw
    if not isinstance(data,dict) or set(data)!={"claims"} or not isinstance(data["claims"],list):
        raise InvalidCitation("Expected a claims array")
    result=[]
    for i,claim in enumerate(data["claims"]):
        if not isinstance(claim,dict) or set(claim)!={"text","source_ids"}:
            raise InvalidCitation(f"Claim {i}: expected text and source_ids")
        text=claim["text"];ids=claim["source_ids"]
        if not isinstance(text,str) or not text.strip():raise InvalidCitation(f"Claim {i}: empty text")
        if not isinstance(ids,list) or not ids or any(not isinstance(x,str) for x in ids):
            raise InvalidCitation(f"Claim {i}: missing source identifiers")
        unknown=set(ids)-set(allowed)
        if unknown:raise InvalidCitation(f"Claim {i}: IDs outside supplied evidence: {sorted(unknown)}")
        # The protocol reserves citation formatting to the program, not the LLM.
        if re.search(r"\bsource[_ ]?ids?\s*[:=]|\[[^\[\]\n]+\]",text,re.I):
            raise InvalidCitation(f"Claim {i}: citations must be in source_ids, not prose")
        result.append({"text":text.strip(),"source_ids":sorted(set(ids))})
    return result

def render_claims(claims):
    return "\n".join(c["text"]+" "+"".join("["+sid+"]" for sid in c["source_ids"]) for c in claims) or "No source-grounded claims generated."

def claims_sources(claims):
    return {sid for c in claims for sid in c["source_ids"]}

class SourceBoundAnswer:
    """Retain the existing graph renderer and split/synthesize flow."""
    def __init__(self,backend):
        self.backend=backend;self.notes=[];self.last_claims=None;self.allowed=set()
    def request(self,stage,system,user,allowed,limit):
        schema=claims_schema(allowed)
        instruction=system+(
            " Return JSON claims with text and source_ids. "
            "Use only supplied evidence and allowed source IDs. Do not put citation labels or brackets in text. "
            "An empty claims array is permitted when no supported statement can be made. "
            "Identifier membership does not establish factual support.")
        raw=self.backend.structured(instruction,user,schema,limit=limit)
        try:claims=validate_claims(raw,allowed)
        except (ValueError,TypeError) as exc:
            self.backend.emit("citation_validation",{"stage":stage,"status":"rejected",
                "allowed_source_ids":sorted(allowed),"raw_output":raw,"error":str(exc)})
            raise
        self.backend.emit("citation_validation",{"stage":stage,"status":"ids_valid_support_unverified",
            "allowed_source_ids":sorted(allowed),"claims":claims,"semantic_support":"not_verified"})
        return claims
    def answer(self,question,context):
        data=json.loads(context);self.allowed=source_ids_in(data);self.notes=[];self.last_claims=None
        ids={n["id"]:"N"+str(i) for i,n in enumerate(data["nodes"])}
        nodes=[{"id":ids[n["id"]],"name":n.get("name",n.get("local_id",n["id"])),
            "context":n.get("context",n.get("description","")),"source_id":n["source_id"]} for n in data["nodes"]]
        within=[];links={}
        for edge in data["edges"]:
            if edge.get("kind")=="cross_layer_candidate":
                key=(ids[edge["source"]],edge.get("type","REFERENCE"))
                links.setdefault(key,[]).append(ids[edge["target"]])
            else:
                within.append({"source":ids[edge["source"]],"target":ids[edge["target"]],
                    "relation":edge.get("description",edge.get("predicate",edge.get("type","RELATED_TO"))),
                    "source_id":edge.get("source_id")})
        relations={"within_layer":within,"cross_layer_candidates":[{"source":k[0],"type":k[1],"targets":v} for k,v in links.items()]}
        encode=lambda obj:json.dumps(obj,ensure_ascii=False,separators=(",",":"))
        full=encode({"nodes":nodes,**relations})
        system="Answer only from supplied graph evidence. Preserve uncertainty, distinguish studies. Similarity links are candidates and do not prove claims."
        if self.backend.token_count(full)+self.backend.token_count(question)<2700:
            claims=self.request("initial",system,"QUESTION: "+question+"\nGRAPH: "+full,source_ids_in({"nodes":nodes,**relations}),600)
            self.notes=claims
        else:
            batches=[];batch=[]
            for node in nodes:
                candidate=batch+[node]
                if batch and self.backend.token_count(encode({"nodes":candidate,**relations}))>2400:
                    batches.append(batch);batch=[node]
                else:batch=candidate
            if batch:batches.append(batch)
            self.backend.emit("answer_context_partition",{"parts":len(batches),"all_selected_nodes_preserved":len(nodes),
                "adaptation":"Existing partition flow with validated source-bound notes"})
            for i,part in enumerate(batches):
                evidence={"nodes":part,**relations}
                claims=self.request("notes:"+str(i),"Extract brief evidence relevant to the question. Do not infer missing facts.",
                    "QUESTION: "+question+"\nGRAPH PART: "+encode(evidence),source_ids_in(evidence),250)
                self.notes.extend(claims)
            allowed=claims_sources(self.notes)
            if not allowed:
                claims=[]
            else:
                claims=self.request("initial",system,"QUESTION: "+question+"\nEVIDENCE NOTES: "+encode({"claims":self.notes}),allowed,600)
        self.last_claims=claims
        return render_claims(claims)
    def refine(self,prompt):
        if self.last_claims is None:raise InvalidCitation("Answer must run before refinement")
        allowed=claims_sources(self.notes)
        if not allowed:return render_claims(self.last_claims)
        claims=self.request("refine","Refine using supplied summary. Preserve citations and uncertainty.",
            prompt+"\nSOURCE-BOUND EVIDENCE NOTES: "+json.dumps({"claims":self.notes},ensure_ascii=False),allowed,700)
        self.last_claims=claims
        return render_claims(claims)
