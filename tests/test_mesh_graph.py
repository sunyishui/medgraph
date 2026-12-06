import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.mesh_graph import mesh_to_graph
from repro.cross_layer import reference_candidates
class MeSHTests(unittest.TestCase):
 def record(self,id,parent):
  return {"id":id,"name":id,"uri":"https://id.nlm.nih.gov/mesh/"+id,
   "scope_note":"official-record-shaped test fixture","broader":parent,"descriptor":{},"concept":{}}
 def test_hierarchy_and_scope_preserved(self):
  g=mesh_to_graph([self.record("D1",["https://id.nlm.nih.gov/mesh/D2"]),self.record("D2",[])],
     embed=lambda t:[1,0],embedding_model="fixture")
  self.assertEqual((g["edges"][0]["source"],g["edges"][0]["target"]),("D1","D2"))
  self.assertEqual(g["nodes"][0]["context"],"official-record-shaped test fixture")
 def test_mesh_match_is_explicit_exception(self):
  a={"id":"m","layer":"middle","types":["CLINICAL ATTRIBUTE"],"source_id":"fixture","embedding":[1,0]}
  b={"id":"d","layer":"bottom","taxonomy":"MeSH","types":["MESH_DESCRIPTOR"],"source_id":"fixture","embedding":[1,0]}
  link=reference_candidates([a,b])["links"][0]
  self.assertEqual(link["type"],"TERMINOLOGY_CANDIDATE")
  self.assertIn("without UMLS",link["matching_policy"])
 def test_non_mesh_type_mismatch_still_not_linked(self):
  a={"id":"m","layer":"middle","types":["TEST"],"source_id":"fixture","embedding":[1,0]}
  b={"id":"d","layer":"bottom","types":["OTHER"],"source_id":"fixture","embedding":[1,0]}
  self.assertEqual(reference_candidates([a,b])["links"],[])
if __name__=="__main__":unittest.main()
