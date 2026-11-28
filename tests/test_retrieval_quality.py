import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.entity_retrieval import rank_entities,expand_neighbours
from repro.quality import audit_graph
class RetrievalTests(unittest.TestCase):
 def test_ranking_uses_query_similarity(self):
  self.assertEqual(rank_entities([1,0],[{"id":"a","embedding":[0,1]},{"id":"b","embedding":[1,0]}],1)[0]["id"],"b")
 def test_hop_and_count_are_not_confused(self):
  edges=[{"source":"a","target":x} for x in ["b","c","d"]]
  self.assertEqual(len(expand_neighbours(["a"],edges,mode="hops",limit=1,directed=True)["nodes"]),4)
  self.assertEqual(len(expand_neighbours(["a"],edges,mode="count",limit=1,directed=True)["nodes"]),2)
 def test_direction_is_explicit(self):
  edges=[{"source":"a","target":"b"}]
  self.assertEqual(len(expand_neighbours(["b"],edges,mode="hops",limit=1,directed=True)["nodes"]),1)
  self.assertEqual(len(expand_neighbours(["b"],edges,mode="hops",limit=1,directed=False)["nodes"]),2)
 def test_self_disavowed_edge_is_flagged(self):
  g={"nodes":[{"name":"a"},{"name":"b"}],"edges":[{"source":"a","target":"b","context":"This relationship is not supported by the original source."}]}
  self.assertEqual(audit_graph(g)["status"],"failed")
 def test_passing_structure_is_not_called_semantically_verified(self):
  g={"nodes":[{"name":"a"},{"name":"b"}],"edges":[{"source":"a","target":"b","context":"Test fixture"}]}
  self.assertEqual(audit_graph(g)["status"],"requires_manual_review")
if __name__=="__main__":unittest.main()
