import unittest,hashlib
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5e4 import create_pcm_app
from tools.historical_replay_g6b2a import cases,seed

class HistoricalReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cm=demo();cls.s,cls.t=cls.cm.__enter__();cls.addClassCleanup(cls.cm.__exit__,None,None,None)
        cls.app=create_pcm_app(cls.s);cls.reader,cls.old,cls.rows=seed(cls.s,cls.app,cls.t);cls.c=TestClient(cls.app);cls.addClassCleanup(cls.c.close)
    def headers(self,token=None):return {'Authorization':'Bearer '+(token or self.reader),'Idempotency-Key':'REPLAY-TEST'}
    def test_four_public_cases(self):self.assertEqual(len(cases()),4);self.assertEqual(len(self.rows),4)
    def test_source_provenance(self):
        for case in cases():
            self.assertIn(case['source_sha256'],case['document']['text']);self.assertIn('PAS UN TICKET PCM RÉEL',case['report']);self.assertTrue(case['document']['synthetic_only'])
    def test_decision_abstains(self):
        self.assertTrue(all(r['issue']=='ESCALATE' and r['authorized_check'] is None and r['authorized_procedure'] is None for r in self.rows))
    def test_read_only(self):self.assertEqual(self.c.get('/pcm/session',headers=self.headers()).json()['grants'],['READ'])
    def test_seed_token_revoked(self):self.assertEqual(self.c.get('/pcm/session',headers=self.headers(self.old)).status_code,401)
    def test_other_seed_tokens_revoked(self):
        for t in self.t.values():self.assertEqual(self.c.get('/pcm/session',headers=self.headers(t)).status_code,401)
    def test_original_reports_preserved(self):
        for case in cases():
            r=self.c.get('/incidents/'+case['id'],headers=self.headers());self.assertEqual(r.status_code,200);self.assertEqual(r.json()['report']['text'],case['report']);self.assertEqual(r.json()['asset_id'],'UNKNOWN')
    def test_no_operational_evidence(self):
        for row in self.rows:
            r=self.c.get('/workspace/incidents/'+row['incident_id']+'/evidence',headers=self.headers());self.assertEqual(r.status_code,200);self.assertEqual(r.json()['evidence'],[])
    def test_published_exact_copy(self):
        for case,row in zip(cases(),self.rows):
            r=self.c.get('/information/documents/'+row['version_id'],headers=self.headers());self.assertEqual(r.status_code,200);self.assertEqual(r.json()['text'],case['document']['text']);self.assertEqual(r.json()['source_sha256'],hashlib.sha256(case['document']['text'].encode()).hexdigest())
    def test_retrieval_boundary(self):
        for row in self.rows:
            r=self.c.get('/ai/retrieval',params={'q':row['version_id']},headers=self.headers());self.assertEqual(r.status_code,200);self.assertEqual(r.json()['hits'],[])
    def test_no_mutations(self):
        for row in self.rows:
            iid=row['incident_id']; r=self.c.post('/incidents/'+iid+'/context',headers=self.headers(),json={'expected_revision':1,'asset_id':'DEMO-A','scope':'A','mode':'NORMAL'});self.assertEqual(r.status_code,403)
            self.assertEqual(self.c.post('/incidents/'+iid+'/evaluate',headers=self.headers(),json={'expected_revision':1}).status_code,403)
    def test_no_governance(self):self.assertEqual(self.c.get('/information/governance',headers=self.headers()).status_code,403)
    def test_no_new_case(self):self.assertEqual(self.c.post('/incidents',headers=self.headers(),json={'incident_id':'NEW','report':'test'}).status_code,403)
if __name__=='__main__':unittest.main()
