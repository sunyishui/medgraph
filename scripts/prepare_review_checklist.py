"""Source-grounded review checklist, never supplied to the generation model."""
import json,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
doc=json.loads((P/"data/open_papers/PMC6031728.json").read_text(encoding="utf-8"))
text=doc["text"]
checks=[
("office_sbp_group_comparison","The degree of change in office SBP did not significantly differ among the intervention groups","Preserve the nonsignificant BETWEEN-GROUP office SBP result; do not turn it into significant office-SBP reduction."),
("daytime_ambulatory_sbp","daytime ambulatory SBP was significantly lower in the D+Ex group","Do not confuse daytime ambulatory SBP with office SBP."),
("combined_intervention","lifestyle modification emphasizing both diet and exercise was effective for lowering BP","Preserve the combined intervention, the BP outcome, and lowering direction."),
("diet_only_comparison","should be favored over diet-only modifications","Preference for the combined intervention is not evidence that diet-only intervention has zero effect.")]
result={"kind":"Assistant-written review checklist based on exact source passages; not training data, not fed to the model, not a benchmark score",
"source_doi":doc["doi"],"checks":[]}
for name,quote,criterion in checks:
    start=text.find(quote)
    if start<0:raise ValueError("Review quote not found: "+name)
    result["checks"].append({"id":name,"quote":quote,"start_char":start,"end_char":start+len(quote),"criterion":criterion,"review_status":"pending"})
o=P/"runs/extraction_v2";o.mkdir(exist_ok=True)
(o/"source_review_checklist.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("Prepared",len(checks),"exact-source review items, not model input")

