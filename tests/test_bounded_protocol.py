import pathlib,sys,json,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.bounded_local_backend import BoundedLocalBackend
class ProtocolTests(unittest.TestCase):
 def capture(self,prompt):
  backend=BoundedLocalBackend.__new__(BoundedLocalBackend);seen=[]
  def structured(s,u,schema,limit):
   seen.append(schema);return "{}"
  backend.structured=structured
  backend.object(prompt,"fixture");return seen[0]
 def test_summary_not_misclassified_as_proposition(self):
  s=self.capture("Return JSON with nonempty title and summary for these propositions. Do not add facts.")
  self.assertEqual(set(s["properties"]),{"title","summary"})
 def test_proposition_schema(self):
  self.assertIn("propositions",self.capture("Convert the source into self-contained factual propositions.")["properties"])
 def test_boolean_topic_schema(self):
  self.assertEqual(self.capture("Return same_topic as a boolean.")["properties"]["same_topic"]["type"],"boolean")
if __name__=="__main__":unittest.main()
