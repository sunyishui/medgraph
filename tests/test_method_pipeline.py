"""Whole-chain integration fixtures, never a real medical experiment."""
import json,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.method_pipeline import run_method
class Chunker:
 def run(self,d,t):
  return {"chunks":[{"id":d+":"+str(i),"document_id":d,"text":x} for i,x in enumerate(t.split("|"))]}
class MethodTests(unittest.TestCase):
 def execute(self,**overrides):
  self.events=[];self.prompts=[];self.refines=[]
  def extract(text):
   return {"entities":[{"entity_name":"A","entity_type":"TEST","description":text},
      {"entity_name":"B","entity_type":"TEST","description":text}],
      "relationships":[{"src":"A","tgt":"B","description":"initial fixture"}]}
  def model(system,user):
   data=json.loads(user);self.prompts.append(data)
   a,b=data["user_entities"];refs=data["linked_reference_ids"][a["id"]]
   return json.dumps({"relationships":[{"source":a["id"],"target":b["id"],
     "predicate":"fixture","description":"conditioned fixture","reference_ids":refs}]})
  bottom={"graph_id":"licensed-fixture","layer":"bottom","review_status":"unreviewed",
     "embedding_model":"fixture","nodes":[{"id":"cui-fixture","types":["TEST"],
     "source_id":"fixture-not-umls","embedding":[1,0]}],"edges":[]}
  kw=dict(top_documents=[{"id":"u","text":"first|second"}],middle_documents=[{"id":"m","text":"reference fixture"}],
    bottom_graphs=[bottom],chunker=Chunker(),extract=extract,embed=lambda x:[1,0],call_model=model,
    token_count=lambda x:len(x)//10,tag=lambda g:{"topic":"fixture"},summarize_tags=lambda ts:{"topic":"fixture"},
    query_tags=lambda q:{"topic":"fixture"},answer=lambda q,c:"fixture answer",
    refine=lambda p:self.refines.append(p) or "fixture refined",question="fixture question",
    emit=lambda s,v:self.events.append((s,v)),allow_unreviewed=True,embedding_model="fixture",
    neighbour_mode="hops",neighbour_limit=2)
  kw.update(overrides);return run_method(**kw)
 def test_all_stages_and_actual_reference_payload(self):
  r=self.execute()
  stages={s for s,v in self.events}
  self.assertTrue({"chunks","extraction","reference_candidates","reference_conditioned_relations","assembled_graphs","tag_tree","answer"}<=stages)
  self.assertEqual(len(self.prompts),2)
  self.assertTrue(all(p["reference_entities"] for p in self.prompts))
  self.assertEqual(len(self.refines),1)
  assembled=next(v for s,v in self.events if s=="assembled_graphs")
  self.assertTrue(all(g["review_status"]=="unreviewed" for g in assembled["graphs"].values()))
  self.assertIn("fixture-not-umls",json.dumps(r["result"]["context"]))
 def test_top_original_relationships_replaced_by_conditioned_ones(self):
  self.execute();a=next(v for s,v in self.events if s=="assembled_graphs")
  edges=next(iter(a["graphs"].values()))["edges"]
  descriptions=[e.get("description") for e in edges if e["kind"]=="within_layer" and e["graph_id"].startswith("top:")]
  self.assertEqual(descriptions,["conditioned fixture"])
 def test_missing_bottom_fails_before_semantic_callbacks(self):
  with self.assertRaises(ValueError):self.execute(bottom_graphs=[])
  self.assertEqual(self.events,[])
 def test_strict_mode_not_silently_approved(self):
  with self.assertRaises(ValueError):self.execute(allow_unreviewed=False)
 def test_duplicate_document_ids_rejected(self):
  with self.assertRaises(ValueError):self.execute(middle_documents=[{"id":"u","text":"fixture"}])
if __name__=="__main__":unittest.main()
