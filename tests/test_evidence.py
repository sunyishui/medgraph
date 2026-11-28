import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.evidence import locate_quote,evidence_record
class EvidenceTests(unittest.TestCase):
 def test_original_offsets_preserved_with_whitespace(self):
  source="Intro. A\n  lower value was observed."
  hit=locate_quote(source,"A lower value")
  self.assertEqual(source[hit["start_char"]:hit["end_char"]],hit["source_text"])
  self.assertEqual(hit["source_text"],"A\n  lower value")
 def test_changed_number_rejected(self):
  self.assertIsNone(locate_quote("The value was 134 mmHg.","The value was 139 mmHg."))
 def test_changed_negation_rejected(self):
  self.assertIsNone(locate_quote("did not significantly differ","did significantly differ"))
 def test_exact_quote_does_not_prove_claim(self):
  r={"source":"A","target":"B","predicate":"increases","evidence_quote":"A lowers B"}
  out=evidence_record("A lowers B.",r,{"A","B"})
  self.assertEqual(out["status"],"requires_semantic_review")
  self.assertEqual(out["semantic_support"],"not_established_by_quote_matching")
 def test_unknown_endpoint_rejected(self):
  r={"source":"A","target":"C","evidence_quote":"A lowers B"}
  self.assertEqual(evidence_record("A lowers B.",r,{"A","B"})["status"],"rejected_structurally")
if __name__=="__main__":unittest.main()
