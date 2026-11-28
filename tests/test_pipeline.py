"""Explicit control-flow fixtures, never medical reproduction results."""
import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.cross_layer import reference_candidates
from repro.retrieval_pipeline import retrieve_and_answer,UnreviewedGraph,validate_graph
from repro.tag_tree import TagTree
def node(i,layer="top",types=None):
 return {"id":i,"layer":layer,"types":types or ["TEST"],"embedding":[1.,0.],"source_id":"fixture:"+i}
class PipelineTests(unittest.TestCase):
 def test_reference_direction_and_provenance(self):
  r=reference_candidates([node("t"),node("m","middle"),node("b","bottom")])
  self.assertEqual({(x["source"],x["target"]) for x in r["links"]},{("t","m"),("m","b")})
  self.assertTrue(all(x["reference_source_id"].startswith("fixture:") for x in r["links"]))
 def test_type_and_threshold_strictness(self):
  self.assertEqual(reference_candidates([node("t"),node("m","middle")],threshold=1)["links"],[])
  self.assertEqual(reference_candidates([node("t"),node("m","middle",["OTHER"])])["links"],[])
 def test_duplicate_identity_rejected(self):
  with self.assertRaises(ValueError):reference_candidates([node("x"),node("x","middle")])
 def test_mixed_vector_dimensions_rejected(self):
  a=node("a");b=node("b","middle");b["embedding"]=[1.]
  with self.assertRaises(ValueError):reference_candidates([a,b])
 def test_unreviewed_graph_stops_before_model(self):
  def forbidden(*a):self.fail("External model callback called on unreviewed graph")
  with self.assertRaises(UnreviewedGraph):
   retrieve_and_answer("q",tree=None,graphs={"g":{"review_status":"failed"}},query_tags=forbidden,
    embed=forbidden,answer=forbidden,refine=forbidden,neighbour_mode="hops",neighbour_limit=1,directed=True)
 def test_route_context_and_reverse_path(self):
  tree=TagTree(lambda x:[1.,0.],lambda xs:{"topic":"fixture"})
  tree.build({"g":{"topic":"fixture"},"other":{"topic":"fixture"}})
  graph={"review_status":"approved","nodes":[node("a"),node("b")],
      "edges":[{"source":"a","target":"b","source_id":"fixture:edge"}]}
  calls=[]
  result=retrieve_and_answer("fixture question",tree=tree,graphs={"g":graph,"other":graph},
     query_tags=lambda q:{"topic":"fixture"},embed=lambda q:[1.,0.],
     answer=lambda q,c:calls.append(c) or "fixture initial",
     refine=lambda p:"fixture refined",neighbour_mode="hops",neighbour_limit=1,directed=True,top_n=1)
  self.assertIn("fixture:edge",calls[0])
  self.assertNotIn('"embedding"',calls[0])
  self.assertEqual([s["node_id"] for s in result["refinement_steps"]],
    [s["node_id"] for s in reversed(result["route"]["path"][:-1])])
  self.assertEqual(result["response"],"fixture refined")
 def test_missing_source_rejected(self):
  g={"review_status":"approved","nodes":[{"id":"a","embedding":[1,0]}],"edges":[]}
  with self.assertRaises(ValueError):validate_graph(g)
if __name__=="__main__":unittest.main()
