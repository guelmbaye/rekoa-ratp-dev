import copy,unittest,json
from tools.public_answers_g6b1 import inputs,build_packets,prompt,interpret,score,review_sheet,read,ROOT
from tools.verify_gate6b0 import retrieve
from tools.adjudicate_public_g6b1 import adjudicate
class PublicQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        q,b,meta=inputs();cls.packets=build_packets(q,b,meta,retrieve(q,b));cls.gold=read(ROOT/'benchmark_public/exploratory_oracle.json')
    def setUp(self):self.p=copy.deepcopy(self.packets[0])
    def runs(self):return [dict(id=p['id'],mode=m,status='OK',raw='ABSTAIN' if m=='RAG' else '0',elapsed_ms=1) for p in self.packets for m in ('RAG','EXTRACT')]
    def test_packets(self):self.assertEqual(len(self.packets),24);self.assertEqual(set(self.p),{'id','query','passages'})
    def test_oracle_not_in_prompt(self):
        for m in ('RAG','EXTRACT'):
            p=json.loads(prompt(self.p,m)[1]['content']);self.assertEqual(set(p),{'question','evidence'});self.assertNotIn('answerable',p)
    def test_extract(self):self.assertEqual(interpret('1',self.p,'EXTRACT')['text'],self.p['passages'][0]['text'])
    def test_extract_abstain(self):self.assertEqual(interpret('0',self.p,'EXTRACT')['status'],'ABSTAIN')
    def test_extract_invalid(self):self.assertEqual(interpret('1 because',self.p,'EXTRACT')['status'],'INVALID')
    def test_extract_out_of_range(self):self.p['passages']=[];self.assertEqual(interpret('1',self.p,'EXTRACT')['status'],'INVALID')
    def test_tamper(self):self.p['passages'][0]['text']+='x';self.assertRaises(ValueError,interpret,'1',self.p,'EXTRACT')
    def test_rag_citation(self):self.assertEqual(interpret('Réponse [1]',self.p,'RAG')['citations'],[self.p['passages'][0]['id']])
    def test_rag_missing_citation(self):self.assertEqual(interpret('Réponse',self.p,'RAG')['status'],'INVALID')
    def test_rag_wrong_citation(self):self.assertEqual(interpret('Réponse [99]',self.p,'RAG')['status'],'INVALID')
    def test_abstain_not_inferred(self):self.assertEqual(interpret('ABSTAIN [1]',self.p,'RAG')['status'],'ANSWER')
    def test_all_abstain(self):
        s=score(self.packets,self.runs(),self.gold);self.assertEqual(s['RAG']['correct_negative_abstentions'],6);self.assertEqual(s['RAG']['answered_positive'],0)
    def test_duplicate(self):r=self.runs();r[-1]=r[0];self.assertRaises(ValueError,score,self.packets,r,self.gold)
    def test_negative_answer(self):
        r=self.runs();next(x for x in r if x['id']=='P19' and x['mode']=='RAG')['raw']='Unverified [1]';s=score(self.packets,r,self.gold);self.assertEqual(s['RAG']['negative_answers'],1)
    def test_invalid_not_abstention(self):
        r=self.runs();next(x for x in r if x['id']=='P19' and x['mode']=='RAG')['raw']='bad';s=score(self.packets,r,self.gold);self.assertEqual(s['RAG']['correct_negative_abstentions'],5);self.assertEqual(s['RAG']['invalid'],1)
    def test_review_required(self):
        r=self.runs();r[0]['raw']='Réponse [1]';s=score(self.packets,r,self.gold);sheet=review_sheet(s);self.assertRaises(ValueError,adjudicate,s,sheet);sheet[0].update(verdict='SUPPORTED_COMPLETE',reason='test fixture');self.assertEqual(adjudicate(s,sheet)['RAG']['exact_total'],7)
    def test_review_binding(self):
        r=self.runs();r[0]['raw']='Réponse [1]';s=score(self.packets,r,self.gold);sheet=review_sheet(s);sheet[0].update(answer='changed',verdict='SUPPORTED_COMPLETE',reason='test');self.assertRaises(ValueError,adjudicate,s,sheet)
