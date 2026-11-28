"""Opt-in debug policy tests: wrong semantics allowed, broken structure still rejected."""
import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.retrieval_pipeline import validate_graph,UnreviewedGraph
class DebugModeTests(unittest.TestCase):
 def graph(self):
  return {"review_status":"unreviewed","nodes":[{"id":"a","embedding":[1,0],"source_id":"fixture"}],"edges":[]}
 def test_default_still_rejects(self):
  with self.assertRaises(UnreviewedGraph):validate_graph(self.graph())
 def test_debug_does_not_relabel_as_approved(self):
  g=self.graph();validate_graph(g,allow_unreviewed=True)
  self.assertEqual(g["review_status"],"unreviewed")
 def test_debug_still_rejects_missing_endpoints(self):
  g=self.graph();g["edges"]=[{"source":"a","target":"missing","source_id":"fixture"}]
  with self.assertRaises(ValueError):validate_graph(g,allow_unreviewed=True)
if __name__=="__main__":unittest.main()
