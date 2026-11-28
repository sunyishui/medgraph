"""Locate exact model-supplied source quotes; not an entailment verifier."""
import re
def locate_quote(source,quote):
    tokens=quote.split()
    if not tokens:return None
    pattern=r"\s+".join(re.escape(x) for x in tokens)
    match=re.search(pattern,source,flags=re.IGNORECASE)
    return {"start_char":match.start(),"end_char":match.end(),"source_text":source[match.start():match.end()]} if match else None
def evidence_record(source,relationship,entity_names):
    span=locate_quote(source,relationship.get("evidence_quote",""))
    valid_endpoints=relationship.get("source") in entity_names and relationship.get("target") in entity_names
    return {"quote_span":span,"endpoints_present":valid_endpoints,
      "status":"requires_semantic_review" if span is not None and valid_endpoints else "rejected_structurally",
      "semantic_support":"not_established_by_quote_matching"}
