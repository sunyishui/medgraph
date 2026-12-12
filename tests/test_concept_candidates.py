"""Artificial identity/linking fixtures, no clinical quality measurement."""
import unittest
from repro.concept_candidates import indexed_candidates


def node(n, layer, name='TEST', types=None, code=None):
    return dict(id=n, layer=layer, name=name, types=types or ['TEST_TYPE'], source_id='FIXTURE',
                identifiers=[] if code is None else [dict(namespace='TEST_NS',code=code)])


class CandidateTests(unittest.TestCase):
    def test_adjacent_layers_and_ambiguity(self):
        r=indexed_candidates([node('a','top'),node('b','middle'),node('c','middle'),node('d','bottom')])
        pairs={(e['source'],e['target']) for e in r['links']}
        self.assertEqual(pairs,{('a','b'),('a','c'),('b','d'),('c','d')})
        self.assertTrue(all(e['type']=='CONCEPT_CANDIDATE' for e in r['links']))

    def test_identifier_is_namespaced_and_type_checked(self):
        a=node('a','top',name='A',code='001')
        b=node('b','middle',name='B',code='001')
        c=node('c','middle',name='C',types=['OTHER'],code='001')
        d=node('d','middle',name='D',code='001');d['identifiers'][0]['namespace']='OTHER'
        self.assertEqual([(e['source'],e['target']) for e in indexed_candidates([a,b,c,d])['links']],[('a','b')])

    def test_budget_exposes_truncation(self):
        r=indexed_candidates([node('a','top'),node('b','middle'),node('c','middle')],max_candidates=1)
        self.assertEqual(len(r['links']),1)
        self.assertEqual(r['overflow'][0]['candidate_count'],2)

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):indexed_candidates([node('a','top'),node('a','bottom')])

    def test_whitespace_only_normalization_preserves_punctuation(self):
        a=node('a','top',name='  Test  Name ');b=node('b','middle',name='test name')
        c=node('c','middle',name='test-name')
        self.assertEqual(len(indexed_candidates([a,b,c])['links']),1)
