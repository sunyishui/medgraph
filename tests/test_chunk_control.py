import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.document_chunking import PaperChunker,paragraphs
from repro.upstream_prompt_catalog import upstream_chunk_prompts
class ChunkTests(unittest.TestCase):
 def chunker(self,*,same=True,limit=20,windows=None,prop=None):
  def belongs(props,meta,window):
   if windows is not None:windows.append(window)
   return same
  return PaperChunker(prop or (lambda t:[t]),lambda p:{"title":"FORMAT TEST","summary":" ".join(p)},belongs,lambda t:len(t.split()),max_chunk_tokens=limit)
 def test_preserves_source_offsets(self):
  text="Alpha beta.\n\nGamma delta."
  for p in paragraphs(text):self.assertEqual(text[p.start:p.end],p.text)
 def test_topic_change_finalizes_chunk(self):
  out=self.chunker(same=False).run("doc","Alpha.\n\nBeta.")
  self.assertEqual(len(out["chunks"]),2)
 def test_token_limit_does_not_drop_propositions(self):
  out=self.chunker(limit=3).run("doc","One two.\n\nThree four.")
  self.assertEqual([x for c in out["chunks"] for x in c["propositions"]],["One two.","Three four."])
  self.assertTrue(all(c["tokens"]<=3 for c in out["chunks"]))
 def test_five_paragraph_window_slides(self):
  windows=[];text="\n\n".join(f"P{i}." for i in range(7))
  self.chunker(windows=windows).run("doc",text)
  self.assertEqual(windows[-1],["P2.","P3.","P4.","P5.","P6."])
 def test_documents_do_not_share_chunks(self):
  c=self.chunker();a=c.run("A","Text.");b=c.run("B","Text.")
  self.assertNotEqual(a["chunks"][0]["id"],b["chunks"][0]["id"])
  self.assertEqual(len(b["chunks"]),1)
 def test_empty_semantic_output_fails(self):
  with self.assertRaises(ValueError):self.chunker(prop=lambda t:[]).run("doc","Nonempty.")
 def test_oversized_proposition_is_not_silently_cut(self):
  with self.assertRaises(ValueError):self.chunker(limit=1).run("doc","Two words.")
 def test_real_upstream_prompts_can_be_located(self):
  p=upstream_chunk_prompts()
  self.assertIn("_get_new_chunk_summary",p["prompts"])
  self.assertIn("_find_relevant_chunk",p["prompts"])
if __name__=="__main__":unittest.main()
