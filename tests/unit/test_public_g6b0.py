import unittest,copy
from tools.verify_gate6b0 import load,score,retrieve,key,read
from packages.retrieval.ranking import segment
class PublicEvidence(unittest.TestCase):
    def setUp(self):self.d,self.q,self.g,self.b=load()
    def test_source_boundary(self):self.assertTrue(all(not d['authorization'] and d['content_type']=='ATTRIBUTED_PARAPHRASE_NOT_ORIGINAL' for d in self.d))
    def test_count(self):self.assertEqual((len(self.d),len(self.b),len(self.q)),(11,14,24))
    def test_integrity(self):
        d=copy.deepcopy(self.d[0]);d['text']+='x';self.assertRaises(ValueError,segment,d)
    def test_oracle_separate(self):self.assertTrue(all(set(q)=={'id','query'} for q in self.q))
    def test_retrieval(self):
        rows=retrieve(self.q,self.b);self.assertEqual(len(rows),24);self.assertTrue(all(set(r['hits'])<={key(b) for b in self.b} for r in rows))
    def test_missing_runs(self):self.assertRaises(ValueError,score,[],self.g)
    def test_negatives_not_claimed(self):
        s=score(retrieve(self.q,self.b),self.g);self.assertEqual(s['unanswerable_questions'],6);self.assertFalse(s['answer_abstention_evaluated'])
    def test_reserved_not_used(self):self.assertTrue(all(q['id'].startswith('P') for q in self.q));self.assertEqual(read('source_limits.json')['raw_operator_tickets'],0)
