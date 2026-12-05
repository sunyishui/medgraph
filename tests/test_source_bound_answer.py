"""Protocol fixtures and historical failure replay; no fresh LLM or entailment test."""
import json,pathlib,re,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.source_bound_answer import InvalidCitation,SourceBoundAnswer,source_ids_in,validate_claims,render_claims

class Backend:
    def __init__(self,outputs,large=False):self.outputs=list(outputs);self.requests=[];self.events=[];self.large=large
    def token_count(self,text):return 3000 if self.large and '"nodes"' in text else len(text)//20
    def structured(self,system,user,schema,limit):
        self.requests.append({"system":system,"user":user,"schema":schema,"limit":limit})
        value=self.outputs.pop(0)
        return json.dumps(value)
    def emit(self,stage,data):self.events.append({"stage":stage,"data":data})

def claims(text="Fixture statement",ids=None):
    return {"claims":[{"text":text,"source_ids":ids or ["paper:a"]}]}

class SourceTests(unittest.TestCase):
    def context(self):
        return json.dumps({"nodes":[{"id":"a","context":"Fixture evidence","source_id":"paper:a"}],"edges":[]})
    def test_existing_backend_answer_and_refine_callbacks_use_guard(self):
        from repro.bounded_local_backend import BoundedLocalBackend
        fixture=Backend([claims("Initial"),claims("Refined")])
        b=BoundedLocalBackend.__new__(BoundedLocalBackend)
        b.structured=fixture.structured;b.token_count=fixture.token_count;b.emit=fixture.emit
        self.assertEqual(b.answer("q",self.context()),"Initial [paper:a]")
        self.assertEqual(b.refine("summary"),"Refined [paper:a]")
    def test_unknown_source_rejected(self):
        with self.assertRaises(InvalidCitation):validate_claims(claims(ids=["unseen"]),{"paper:a"})
    def test_source_fields_cannot_be_omitted(self):
        with self.assertRaises(InvalidCitation):validate_claims({"claims":[{"text":"no source"}]},{"paper:a"})
    def test_identifiers_not_inferred_from_free_text(self):
        self.assertEqual(source_ids_in({"text":"Source_id: 001","source_id":"actual"}),{"actual"})
    def test_valid_id_does_not_prove_claim(self):
        data=validate_claims(claims("Opposite of the evidence"),{"paper:a"})
        self.assertEqual(data[0]["text"],"Opposite of the evidence")
    def test_embedded_freeform_citation_rejected(self):
        for text in ("Fixture (Source_id: 001)","Fixture [001]"):
            with self.assertRaises(InvalidCitation):validate_claims(claims(text),{"paper:a"})
    def test_sources_rendered_by_program(self):
        b=Backend([claims()]);a=SourceBoundAnswer(b)
        self.assertEqual(a.answer("question",self.context()),"Fixture statement [paper:a]")
    def test_notes_kept_as_structured_source_records(self):
        b=Backend([claims("Note"),claims("Initial"),claims("Refined")],large=True);a=SourceBoundAnswer(b)
        a.answer("question",self.context());result=a.refine("QUESTION: q\nLAST RESPONSE: Initial\nSUMMARY: fixture")
        self.assertEqual(result,"Refined [paper:a]")
        self.assertIn('"source_ids":["paper:a"]',b.requests[1]["user"])
        self.assertIn("paper:a",b.requests[2]["user"])
        self.assertEqual([e["data"]["stage"] for e in b.events if e["stage"]=="citation_validation"],["notes:0","initial","refine"])
    def test_bad_notes_stop_synthesis(self):
        b=Backend([claims(ids=["unseen"])],large=True)
        with self.assertRaises(InvalidCitation):SourceBoundAnswer(b).answer("q",self.context())
        self.assertEqual(len(b.requests),1);self.assertEqual(b.events[-1]["data"]["status"],"rejected")
    def test_bad_initial_answer_rejected(self):
        b=Backend([claims(ids=["unseen"])])
        with self.assertRaises(InvalidCitation):SourceBoundAnswer(b).answer("q",self.context())
    def test_bad_refinement_rejected(self):
        b=Backend([claims(),claims(ids=["unseen"])]);a=SourceBoundAnswer(b);a.answer("q",self.context())
        with self.assertRaises(InvalidCitation):a.refine("summary")
    def test_missing_answer_refinement_rejected(self):
        with self.assertRaises(InvalidCitation):SourceBoundAnswer(Backend([])).refine("summary")
    def test_empty_claims_are_explicit(self):
        b=Backend([{"claims":[]}]);a=SourceBoundAnswer(b)
        self.assertEqual(a.answer("q",self.context()),"No source-grounded claims generated.")
    def test_no_sources_in_input_rejected(self):
        with self.assertRaises(InvalidCitation):SourceBoundAnswer(Backend([])).answer("q",json.dumps({"nodes":[],"edges":[]}))

if __name__=="__main__":unittest.main()
