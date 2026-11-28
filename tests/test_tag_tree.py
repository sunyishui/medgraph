"""Algorithmic tests; synthetic vectors are NOT medical experiment results."""
import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.tag_tree import TagTree,cosine
class TreeTests(unittest.TestCase):
    def embed(self,text):
        t=text.lower()
        if "bp" in t:return [1,0]
        if "glucose" in t:return [0,1]
        return [1,1]
    def summarize(self,tags):return {"PROBLEM":" ".join(x["PROBLEM"] for x in tags)}
    def tree(self,max_levels=12):
        return TagTree(self.embed,self.summarize,max_levels).build({
            "a":{"PROBLEM":"bp"},"b":{"PROBLEM":"bp pressure"},
            "c":{"PROBLEM":"glucose"},"d":{"PROBLEM":"glucose control"}})
    def test_every_leaf_present_exactly_once(self):
        tree=self.tree()
        seen=[]
        def walk(n):
            node=tree.nodes[n]
            if not node.children:seen.append(node.graph_id)
            for child in node.children:walk(child)
        for root in tree.roots:walk(root)
        self.assertEqual(sorted(seen),["a","b","c","d"])
    def test_route_chooses_relevant_leaf(self):
        tree=self.tree();r=tree.route({"PROBLEM":"bp"})
        self.assertIn(r["graph_id"],["a","b"])
        ids=[x["node_id"] for x in r["path"]]
        for parent,child in zip(ids,ids[1:]):self.assertIn(child,tree.nodes[parent].children)
    def test_refinement_is_reverse_ancestor_path(self):
        tree=self.tree();r=tree.route({"PROBLEM":"glucose"});calls=[]
        def fake(prompt):calls.append(prompt);return "test response"
        _,steps=tree.refine("test question","initial",r,fake)
        expected=[x["node_id"] for x in reversed(r["path"][:-1])]
        self.assertEqual([x["node_id"] for x in steps],expected)
        self.assertEqual(len(calls),len(expected))
    def test_max_depth_keeps_forest(self):
        tree=self.tree(1)
        self.assertEqual(len(tree.roots),4)
        self.assertIn(tree.route({"PROBLEM":"glucose"})["graph_id"],["c","d"])
    def test_single_leaf(self):
        tree=TagTree(self.embed,self.summarize).build({"x":{"PROBLEM":"bp"}})
        r=tree.route({"PROBLEM":"bp"})
        self.assertEqual(r["graph_id"],"x")
        self.assertEqual(tree.refine("q","a",r,lambda p:None),("a",[]))
    def test_invalid_empty_tags(self):
        with self.assertRaises(ValueError):TagTree(self.embed,self.summarize).build({"x":{}})
    def test_zero_vector(self):self.assertEqual(cosine([0,0],[1,0]),0)
if __name__=="__main__":unittest.main()
