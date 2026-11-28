import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.umls_graph import subset_to_graph
class UMLSGraphTests(unittest.TestCase):
 def subset(self):
  def concept(c):
   return {"cui":c,"names":[{"name":c,"source":"FIXTURE","is_preferred":True}],
    "definitions":[{"text":"format fixture only","source":"FIXTURE"}],
    "semantic_types":[{"name":"TEST","tui":"fixture"}]}
  return {"status":"subset_prepared","release":"TEST_NOT_REAL_UMLS","missing_requested_cuis":[],
   "source_vocabularies":["FIXTURE"],"concepts":[concept("x"),concept("y")],
   "raw_relations":[{"cui1":"x","cui2":"y","rel":"RO","rela":"fixture_relation","source":"FIXTURE",
      "aui1":"atomx","aui2":"atomy"}]}
 def test_second_to_first_direction_preserves_atom_fields(self):
  g=subset_to_graph(self.subset(),embed=lambda t:[1,0],embedding_model="fixture")
  e=g["edges"][0];self.assertEqual((e["source"],e["target"]),("y","x"))
  self.assertEqual(e["raw_record"]["aui2"],"atomy")
  self.assertEqual(g["review_status"],"unreviewed")
 def test_missing_subset_refused(self):
  s=self.subset();s["missing_requested_cuis"]=["z"]
  with self.assertRaises(ValueError):subset_to_graph(s,embed=lambda t:[1,0],embedding_model="fixture")
 def test_name_type_and_definition_are_in_embedding(self):
  seen=[];subset_to_graph(self.subset(),embed=lambda t:seen.append(t) or [1,0],embedding_model="fixture")
  self.assertIn("type: TEST",seen[0]);self.assertIn("format fixture only",seen[0])
 def test_no_invented_relation_decoding(self):
  g=subset_to_graph(self.subset(),embed=lambda t:[1,0],embedding_model="fixture")
  self.assertEqual(g["edges"][0]["predicate_code"],"fixture_relation")
  self.assertNotIn("description",g["edges"][0])
if __name__=="__main__":unittest.main()
