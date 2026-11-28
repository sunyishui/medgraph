"""Protocol fixtures only, not successful medical extraction."""
import json,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.reference_relations import generate_relationships,build_relationship_input
class ReferenceRelationTests(unittest.TestCase):
 def setUp(self):
  self.chunk={"id":"c","document_id":"doc","text":"fixture text"}
  self.es=[{"id":i,"name":i,"type":"TEST","context":"fixture","source_id":"doc","chunk_id":"c"} for i in ["a","b"]]
  self.refs=[{"id":i,"name":i,"type":"TEST","context":"reference fixture","source_id":"paper:"+i} for i in ["r","unused"]]
  self.links=[{"source":"a","target":"r"}]
 def run_output(self,data):
  return generate_relationships(self.chunk,self.es,self.refs,self.links,
   call_model=lambda s,u:json.dumps(data),token_count=len,max_input_tokens=10000)
 def relation(self):
  return {"source":"a","target":"b","predicate":"fixture","description":"fixture only","reference_ids":["r"]}
 def test_linked_reference_is_actually_in_model_input(self):
  seen=[]
  r=generate_relationships(self.chunk,self.es,self.refs,self.links,token_count=len,max_input_tokens=10000,
    call_model=lambda s,u:seen.append(json.loads(u)) or '{"relationships":[]}')
  self.assertEqual([x["id"] for x in seen[0]["reference_entities"]],["r"])
  self.assertEqual(r["status"],"no_relationships_generated")
 def test_source_and_reference_provenance_survives(self):
  r=self.run_output({"relationships":[self.relation()]})
  self.assertEqual(r["relationships"][0]["reference_source_ids"],["paper:r"])
  self.assertEqual(r["status"],"requires_semantic_review")
 def test_bad_endpoints_and_invented_references_rejected(self):
  for field,value in [("target","r"),("reference_ids",["invented"]),("reference_ids",["unused"])]:
   r=self.relation();r[field]=value
   result=self.run_output({"relationships":[r]})
   self.assertEqual(result["status"],"failed_output_validation")
   self.assertEqual(result["relationships"],[])
 def test_budget_failure_does_not_call_model(self):
  def forbidden(*a):self.fail("Model called")
  with self.assertRaises(ValueError):
   generate_relationships(self.chunk,self.es,self.refs,self.links,call_model=forbidden,token_count=len,max_input_tokens=1)
 def test_different_user_chunk_rejected(self):
  self.es[0]["chunk_id"]="other"
  with self.assertRaises(ValueError):
   build_relationship_input(self.chunk,self.es,self.refs,self.links,token_count=len)
 def test_invalid_json_retained_without_partial_graph(self):
  r=generate_relationships(self.chunk,self.es,self.refs,self.links,call_model=lambda *a:"bad output",token_count=len)
  self.assertEqual(r["raw_output"],"bad output")
  self.assertEqual(r["status"],"failed_output_validation")
 def test_no_reference_is_not_fabricated(self):
  self.links=[]
  r=self.relation();r["reference_ids"]=[]
  self.assertEqual(self.run_output({"relationships":[r]})["relationships"][0]["reference_source_ids"],[])
 def test_failed_batch_discards_partial_accepted_records(self):
  bad=self.relation();bad["target"]="unknown"
  self.assertEqual(self.run_output({"relationships":[self.relation(),bad]})["relationships"],[])
 def test_debug_keeps_wrong_reference_with_explicit_alignment_flag(self):
  r=self.relation();r["reference_ids"]=["unused"]
  out=generate_relationships(self.chunk,self.es,self.refs,self.links,
   call_model=lambda s,u:json.dumps({"relationships":[r]}),token_count=len,max_input_tokens=10000,
   allow_unverified_references=True)
  self.assertEqual(out["relationships"][0]["unaligned_reference_ids"],["unused"])
  self.assertEqual(out["relationships"][0]["review_status"],"requires_semantic_review")
if __name__=="__main__":unittest.main()
