"""Synthetic integration fixtures only; no UMLS or medical facts are simulated as real."""
import copy,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.graph_assembly import assemble_three_layers,scoped_id
from repro.retrieval_pipeline import retrieve_and_answer,UnreviewedGraph
from repro.tag_tree import TagTree
def graph(gid,layer):
 return {"graph_id":gid,"layer":layer,"review_status":"approved","embedding_model":"fixture-v1",
  "nodes":[{"id":"same-name","types":["TEST"],"embedding":[1.,0.],"source_id":"fixture:"+gid}],
  "edges":[]}
class AssemblyTests(unittest.TestCase):
 def setUp(self):self.gs=[graph("t","top"),graph("m","middle"),graph("b","bottom")]
 def test_same_local_name_is_not_merged_across_layers(self):
  r=assemble_three_layers(self.gs)
  self.assertEqual(len({n["id"] for n in r["graphs"]["t"]["nodes"]}),3)
  self.assertEqual(r["counts"]["reference_candidates"],2)
 def test_missing_layer_is_not_silently_replaced(self):
  with self.assertRaises(ValueError):assemble_three_layers(self.gs[:-1])
 def test_unreviewed_layer_rejected(self):
  self.gs[1]["review_status"]="failed"
  with self.assertRaises(UnreviewedGraph):assemble_three_layers(self.gs)
 def test_inputs_not_mutated_and_sources_preserved(self):
  saved=copy.deepcopy(self.gs);r=assemble_three_layers(self.gs)
  self.assertEqual(saved,self.gs)
  self.assertEqual({n["source_id"] for n in r["graphs"]["t"]["nodes"]},{"fixture:t","fixture:m","fixture:b"})
 def test_no_other_user_graph_leaks(self):
  self.gs.append(graph("other-user","top"));r=assemble_three_layers(self.gs)
  self.assertNotIn(scoped_id("other-user","same-name"),{n["id"] for n in r["graphs"]["t"]["nodes"]})
 def test_embedding_identity_and_budget(self):
  with self.assertRaises(ValueError):assemble_three_layers(self.gs,max_nodes=2)
  self.gs[-1]["embedding_model"]="other"
  with self.assertRaises(ValueError):assemble_three_layers(self.gs)
 def test_two_reference_edges_reach_bottom_with_explicit_hops(self):
  views=assemble_three_layers(self.gs)["graphs"]
  tree=TagTree(lambda t:[1,0],lambda ts:{"topic":"fixture"}).build({"t":{"topic":"fixture"}})
  contexts=[]
  for hops in (1,2):
   result=retrieve_and_answer("fixture",tree=tree,graphs=views,query_tags=lambda q:{"topic":"fixture"},
     embed=lambda q:[1,0],answer=lambda q,c:contexts.append(c) or "fixture answer",
     refine=lambda p:"fixture",neighbour_mode="hops",neighbour_limit=hops,directed=True)
   self.assertEqual(len(result["ranked_entities"]),1)
   self.assertEqual(len(result["context"]["nodes"]),hops+1)
  self.assertIn("fixture:b",contexts[-1])
 def test_invalid_seed_cannot_invoke_answer(self):
  views=assemble_three_layers(self.gs)["graphs"];views["t"]["seed_node_ids"]=["missing"]
  def forbidden(*a):self.fail("Callback invoked")
  with self.assertRaises(ValueError):
   retrieve_and_answer("q",tree=None,graphs=views,query_tags=forbidden,embed=forbidden,
      answer=forbidden,refine=forbidden,neighbour_mode="hops",neighbour_limit=2,directed=True)
if __name__=="__main__":unittest.main()
