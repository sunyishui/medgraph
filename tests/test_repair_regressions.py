"""Regression fixtures test provenance/control flow, not medical accuracy."""
import json
import unittest
from repro.bounded_local_backend import BoundedLocalBackend, CharacterBoundError, reject_saturated_strings
from repro.grounded_local_backend import GroundedLocalBackend
from repro.grounded_answer import source_evidence, select_evidence, grounded_answer
from repro.tag_tree import TagTree
from repro.retrieval_pipeline import retrieve_and_answer
from repro.method_pipeline import run_method
import test_method_pipeline as fixture_module


class GroundedAnswerTests(unittest.TestCase):
    def context(self):
        return {"nodes":[
            {"id":"a","layer":"top","source_id":"paper:a",
             "source_paragraphs":[{"start":0,"text":"Diet was studied. Home exercise was an intervention."}]},
            {"id":"duplicate","layer":"top","source_id":"paper:a",
             "source_paragraphs":[{"start":0,"text":"Diet was studied. Home exercise was an intervention."}]},
            {"id":"b","layer":"top","source_id":"paper:b",
             "source_paragraphs":[{"text":"Timed eating was studied."}]},
            {"id":"mesh","layer":"bottom","source_id":"mesh:a",
             "source_text":"Unreviewed terminology is not a trial finding."}]}
    def test_original_evidence_survives_missing_intervention_node(self):
        text,audit=grounded_answer("Which interventions?",self.context(),
            lambda q,b:[x["evidence_id"] for x in b],len,input_budget=1000)
        self.assertIn("Home exercise",text)
        self.assertIn("Timed eating",text)
        self.assertIn("[paper:a]",text)
        self.assertIn("[paper:b]",text)
        self.assertNotIn("mesh:a",text)
        self.assertEqual(audit["candidate_count"],3)
        self.assertEqual(audit["processed_count"],3)
        self.assertFalse(audit["semantic_completeness_verified"])
    def test_qualifier_is_restored_when_model_selects_only_intervention(self):
        context={"nodes":[{"source_id":"study",
            "source_paragraphs":[{"text":"Timed eating was studied. Its effect on blood pressure remains unclear."}]}]}
        text,audit=grounded_answer("Which interventions?",context,
            lambda q,b:[next(x["evidence_id"] for x in b if x["quote"].startswith("Timed"))],
            len,input_budget=1000)
        self.assertIn("remains unclear",text)
        self.assertEqual(len(audit["selected"]),1)
        self.assertEqual(len(audit["answer_evidence"]),2)
        self.assertEqual(len(audit["context_added_ids"]),1)
    def test_unselected_source_is_not_silently_added_to_answer(self):
        text,audit=grounded_answer("q",self.context(),
            lambda q,b:[x["evidence_id"] for x in b] if b[0]["source_id"]=="paper:a" else [],
            len,input_budget=1000)
        self.assertNotIn("[paper:b]",text)
        self.assertEqual(audit["candidate_count"],3)
        self.assertEqual(len(audit["answer_evidence"]),2)
    def test_unknown_or_cross_source_id_is_rejected(self):
        candidates=source_evidence(self.context())
        other=next(e["evidence_id"] for e in candidates if e["source_id"]=="paper:b")
        with self.assertRaises(ValueError):
            select_evidence("q",candidates,lambda q,b:[other],len,input_budget=1000)
    def test_missing_original_is_not_replaced_by_model_description(self):
        with self.assertRaises(ValueError):
            grounded_answer("q",{"nodes":[{"id":"a","source_id":"a","context":"generated"}]},
                            lambda q,b:[],len)
    def test_duplicate_selection_is_rejected(self):
        with self.assertRaises(ValueError):
            select_evidence("q",source_evidence(self.context()),
                lambda q,b:[b[0]["evidence_id"]]*2,len,input_budget=1000)
    def test_oversize_sentence_is_not_cut(self):
        with self.assertRaises(ValueError):
            select_evidence("q",source_evidence(self.context()),lambda q,b:[],len,input_budget=10)
    def test_zero_selection_has_explicit_status(self):
        text,audit=grounded_answer("q",self.context(),lambda q,b:[],len,input_budget=1000)
        self.assertIn("No relevant evidence was selected",text)
        self.assertTrue(all(d["status"]=="no_evidence_selected" for d in audit["decisions"]))
    def test_every_quote_round_trips_to_source(self):
        original="First sentence.\n\nNext sentence has  two spaces. Final fragment"
        context={"nodes":[{"source_id":"s","source_paragraphs":[{"text":original}]}]}
        for item in source_evidence(context):
            self.assertEqual(original[item["start_in_paragraph"]:item["end_in_paragraph"]],item["quote"])


class RoutingRepairTests(unittest.TestCase):
    def tree(self,floor=None):
        return TagTree(lambda t:[1,0] if "first" in t else [0,1],
                       lambda tags:{"topic":"first"},min_similarity=floor).build({
                       "a":{"topic":"first"},"b":{"topic":"second"}})
    def test_floor_prevents_unrelated_pair_merge(self):
        tree=self.tree(.5)
        self.assertEqual(len(tree.roots),2)
        self.assertEqual(tree.events[0]["dynamic_cutoff"],0)
        self.assertEqual(tree.events[0]["cutoff"],.5)
    def test_routes_keep_real_parent_child_paths(self):
        tree=self.tree()
        routes=tree.routes({"topic":"first"},2)
        self.assertEqual({r["graph_id"] for r in routes},{"a","b"})
        for route in routes:
            for parent,child in zip(route["path"],route["path"][1:]):
                self.assertIn(child["node_id"],tree.nodes[parent["node_id"]].children)
    def graph(self,gid):
        return {"review_status":"approved","nodes":[
            {"id":gid,"source_id":"paper:"+gid,"embedding":[1,0]}],
            "edges":[],"seed_node_ids":[gid]}
    def test_multiple_routes_reach_both_sources_before_answer(self):
        result=retrieve_and_answer("q",tree=self.tree(),graphs={k:self.graph(k) for k in ("a","b")},
            query_tags=lambda q:{"topic":"first"},embed=lambda q:[1,0],
            answer=lambda q,c:c,refine=lambda p:self.fail("Ungrounded refinement invoked"),
            neighbour_mode="hops",neighbour_limit=0,directed=True,
            route_count=2,refine_answer=False)
        self.assertEqual({n["source_id"] for n in result["context"]["nodes"]},{"paper:a","paper:b"})
        self.assertEqual(result["refinement_steps"],[])
    def test_tight_ranking_budget_preserves_each_selected_route(self):
        a=self.graph("a")
        a["nodes"].extend({"id":"a"+str(i),"source_id":"paper:a","embedding":[1,0]} for i in range(5))
        a["seed_node_ids"]=[n["id"] for n in a["nodes"]]
        b=self.graph("b"); b["nodes"][0]["embedding"]=[0,1]
        result=retrieve_and_answer("q",tree=self.tree(),graphs={"a":a,"b":b},
            query_tags=lambda q:{"topic":"first"},embed=lambda q:[1,0],
            answer=lambda q,c:c,refine=lambda p:"unused",
            neighbour_mode="hops",neighbour_limit=0,directed=True,
            route_count=2,refine_answer=False,top_n=2)
        self.assertEqual({n["source_id"] for n in result["context"]["nodes"]},{"paper:a","paper:b"})
        self.assertEqual(sum(result["ranking_budgets"].values()),2)
    def test_unsafe_multiple_route_refinement_rejected_before_callbacks(self):
        with self.assertRaises(ValueError):
            retrieve_and_answer("q",tree=self.tree(),graphs={"a":self.graph("a")},
                query_tags=lambda q:self.fail("Semantic callback invoked"),embed=lambda q:[1,0],
                answer=lambda q,c:"a",refine=lambda p:"a",neighbour_mode="hops",
                neighbour_limit=0,directed=True,route_count=2)


class RelationCompactionTests(unittest.TestCase):
    def payload(self):
        return {"chunk":{"id":"chunk","document_id":"paper","text":"Original source text.","source_paragraphs":[{"text":"duplicate"}]},
                "user_entities":[{"id":"long:user:one","name":"A","type":"T","context":"A context",
                                  "source_id":"paper","source_text":"duplicate"} ,
                                 {"id":"long:user:two","name":"B","type":"T","context":"B context","source_id":"paper"}],
                "reference_entities":[{"id":"long:reference","name":"R","type":"T","context":"reference context","source_id":"reference"}],
                "linked_reference_ids":{"long:user:one":["long:reference"],"long:user:two":[]},
                "reference_semantics":"candidate only"}
    def test_compact_relation_ids_round_trip_without_losing_source_text(self):
        backend=GroundedLocalBackend.__new__(GroundedLocalBackend);seen=[]
        backend.emit=lambda *args:None
        def structured(system,user,schema,limit):
            seen.append(json.loads(user))
            return json.dumps({"relationships":[{"source":"U0","target":"U1","predicate":"p",
                                                "description":"fixture","reference_ids":["R0"]}]})
        backend.structured=structured
        result=json.loads(backend.relation_call("system",json.dumps(self.payload())))
        self.assertEqual(result["relationships"][0]["source"],"long:user:one")
        self.assertEqual(result["relationships"][0]["reference_ids"],["long:reference"])
        self.assertEqual(seen[0]["chunk"]["text"],"Original source text.")
        self.assertEqual(seen[0]["user_entities"][0]["context"],"A context")
        self.assertNotIn("source_text",seen[0]["user_entities"][0])
    def test_unknown_compact_id_is_rejected(self):
        backend=GroundedLocalBackend.__new__(GroundedLocalBackend)
        backend.emit=lambda *args:None
        backend.structured=lambda *args,**kw:json.dumps({"relationships":[{"source":"unknown","target":"U1","reference_ids":[]}]})
        with self.assertRaises(ValueError):backend.relation_call("s",json.dumps(self.payload()))


class BoundTests(unittest.TestCase):
    def test_boundary_hit_fails_in_nested_schema(self):
        schema={"type":"object","properties":{"items":{"type":"array","items":{"type":"string","maxLength":3}}}}
        with self.assertRaises(ValueError):reject_saturated_strings({"items":["abc"]},schema)
        reject_saturated_strings({"items":["ab"]},schema)
    def test_character_bound_triggers_explicit_bounded_reprocessing(self):
        backend=BoundedLocalBackend.__new__(BoundedLocalBackend);attempts=[];events=[]
        backend.emit=lambda stage,data:events.append((stage,data))
        def once(system,user,schema,limit):
            attempts.append(schema["maxLength"])
            if len(attempts)==1:raise CharacterBoundError("fixture boundary")
            return '"complete fixture"'
        backend._structured_once=once
        self.assertEqual(backend.structured("s","u",{"type":"string","maxLength":80}),'"complete fixture"')
        self.assertEqual(attempts,[80,160])
        self.assertEqual(events[0][0],"schema_reprocess")
    def test_schema_retry_does_not_loop_without_bound(self):
        backend=BoundedLocalBackend.__new__(BoundedLocalBackend);attempts=[]
        backend.emit=lambda *args:None
        def once(*args,**kwargs):
            attempts.append(True)
            raise CharacterBoundError("fixture boundary")
        backend._structured_once=once
        with self.assertRaises(CharacterBoundError):
            backend.structured("s","u",{"type":"string","maxLength":80})
        self.assertEqual(len(attempts),3)
    def test_relaxed_proposition_schema_does_not_reuse_old_limit(self):
        backend=BoundedLocalBackend.__new__(BoundedLocalBackend);seen=[]
        backend.structured=lambda system,user,schema,limit:seen.append(schema) or "{}"
        backend.object("Convert the source into self-contained factual propositions.","source")
        self.assertEqual(seen[0]["properties"]["propositions"]["items"]["maxLength"],600)


class StageCheckpointTests(unittest.TestCase):
    def test_extraction_checkpoint_stops_before_relationship_calls(self):
        fixture=fixture_module.MethodTests();result=fixture.execute(stop_after="extraction")
        self.assertEqual((result["status"],result["stage"]),("paused","extraction"))
        self.assertEqual(fixture.prompts,[])
        self.assertNotIn("reference_candidates",[stage for stage,data in fixture.events])
    def test_relations_checkpoint_stops_before_assembly(self):
        fixture=fixture_module.MethodTests();result=fixture.execute(stop_after="relations")
        self.assertEqual(result["stage"],"relations")
        self.assertEqual(len(fixture.prompts),2)
        self.assertNotIn("assembled_graphs",[stage for stage,data in fixture.events])
    def test_assembly_checkpoint_stops_before_tagging(self):
        fixture=fixture_module.MethodTests();result=fixture.execute(stop_after="assembly")
        self.assertEqual(result["stage"],"assembly")
        self.assertNotIn("tag_tree",[stage for stage,data in fixture.events])
    def test_tag_checkpoint_stops_before_answer(self):
        fixture=fixture_module.MethodTests();result=fixture.execute(stop_after="tag_tree")
        self.assertEqual(result["stage"],"tag_tree")
        self.assertNotIn("answer",[stage for stage,data in fixture.events])


class SourceInputRepairTests(unittest.TestCase):
    def test_source_policy_requires_original_paragraphs(self):
        fixture=fixture_module.MethodTests()
        with self.assertRaisesRegex(ValueError,"Original source paragraphs"):
            fixture.execute(extraction_input="source_paragraphs")
    def test_original_input_is_used_in_extraction_and_relation_generation(self):
        class SourceChunker(fixture_module.Chunker):
            def run(self,d,t):
                result=super().run(d,t)
                for chunk in result["chunks"]:
                    chunk["source_paragraphs"]=[{"index":0,"start":0,"end":len(t),"text":t}]
                    chunk["text"]="LOSSY GENERATED PROPOSITION"
                return result
        fixture=fixture_module.MethodTests()
        fixture.execute(chunker=SourceChunker(),extraction_input="source_paragraphs")
        extraction_events=[v for stage,v in fixture.events if stage=="extraction"]
        self.assertTrue(all(e["input_policy"]=="source_paragraphs" for e in extraction_events))
        self.assertTrue(all("LOSSY" not in e["input_text"] for e in extraction_events))
        self.assertTrue(all("LOSSY" not in p["chunk"]["text"] for p in fixture.prompts))
        assembled=next(v for stage,v in fixture.events if stage=="assembled_graphs")
        self.assertTrue(all(n.get("source_paragraphs") for n in assembled["graphs"]["top:u:0"]["nodes"] if n["layer"]=="top"))

if __name__=="__main__":unittest.main()
