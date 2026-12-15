import csv,io,tempfile,unittest,uuid
from pathlib import Path
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed,PathRunner
from tools.adaptive_g6b2c import History
from apps.api.pcm_6b2c import create_pcm_app

class Adaptive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=demo();cls.s,cls.tokens=cls.ctx.__enter__();cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name)/'fixture.csv'
        with p.open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f);w.writerow(['row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return']);w.writerows([
            ['1','2026-10-01T12:00:00','added','FIXTURE-A','2026-10-01','Door problem','false','unknown'],
            ['2','2026-10-01T13:00:00','removed','FIXTURE-A','2026-10-01','Door problem','false','unknown'],
            ['3','2026-10-02T12:00:00','added','FIXTURE-A','2026-10-02','Mechanical issue','false','unknown'],
            ['4','2026-10-02T12:00:00','added','FIXTURE-B','2026-10-02','Door problem','true','unknown'],
            ['5','2026-10-02T12:00:00','added','FIXTURE-C','2026-10-02','Door problem','false','unknown']])
        cls.history=History(p);cls.app=create_pcm_app(cls.s,cls.history);cls.t=seed(cls.s,cls.app,cls.tokens);cls.c=TestClient(cls.app);cls.h={'Authorization':'Bearer '+cls.t}
    @classmethod
    def tearDownClass(cls):cls.c.close();cls.tmp.cleanup();cls.ctx.__exit__(None,None,None)
    def case(self):
        iid='ADAPT-'+uuid.uuid4().hex;self.s.create(self.t,'CREATE-'+iid,{'incident_id':iid,'report':'Exercice fictif, signalement incomplet.'});return PathRunner(self.c,self.t,iid)
    def q(self,p,status=200,rev=None):return p.call('/maintenance/incidents/'+p.iid+'/qualification?revision='+str(p.rev if rev is None else rev),status=status)
    def next(self,p,kind):r=self.q(p);self.assertEqual(r['next']['kind'],kind);self.assertTrue(r['not_authorization']);self.assertNotIn('decision_id',r);return r
    def test_open_generic(self):self.next(self.case(),'BEGIN')
    def test_context_missing(self):p=self.case();p.cmd('begin');self.next(p,'IDENTIFY_CONTEXT')
    def test_context_first_question(self):p=self.case();p.qualify();self.next(p,'REPORT_C1')
    def test_report_not_evidence(self):p=self.case();p.qualify();p.cmd('evidence',code='C1',value=True,evidence_id='P-1');r=self.next(p,'REVIEW_REPORT');self.assertEqual(r['hypotheses'][0]['observed_truth'],'UNKNOWN');p.evaluate('ESCALATE')
    def test_pending_unknown_review(self):p=self.case();p.qualify();p.cmd('evidence',code='C1',value=None,evidence_id='P-1');self.next(p,'REVIEW_REPORT')
    def test_confirmed_unknown_wait(self):p=self.case();p.qualify();p.obs('C1',None);self.next(p,'WAIT_INFORMATION')
    def test_adaptive_g2_path(self):
        p=self.case();p.qualify();p.obs('C1');r=self.next(p,'EVALUATE');self.assertEqual(r['hypotheses'][0]['assessment'],'SUPPORTED');self.assertEqual(r['hypotheses'][1]['assessment'],'UNDETERMINED');p.check();r=self.next(p,'EVALUATE');self.assertTrue(all(x['assessment']=='SUPPORTED' for x in r['hypotheses']));p.guide();self.next(p,'SERVER_WORKFLOW');p.outcome();self.next(p,'SERVER_WORKFLOW')
    def test_false(self):p=self.case();p.qualify();p.obs('C1',False);r=self.next(p,'EVALUATE');self.assertEqual(r['hypotheses'][0]['assessment'],'CONTRADICTED');p.evaluate('BLOCKED')
    def test_conflict(self):p=self.case();p.qualify();p.obs('C1',True);p.obs('C1',False);r=self.next(p,'REVIEW_CONFLICT');self.assertEqual(r['hypotheses'][0]['assessment'],'CONFLICT');p.evaluate('BLOCKED')
    def test_wrong_role_scope(self):p=self.case();p.cmd('begin');p.ctx('DEMO-B','B');r=self.next(p,'EVALUATE');self.assertFalse(r['hypotheses']);p.evaluate('ESCALATE')
    def test_aba(self):p=self.case();p.qualify();p.obs('C1');p.check();self.next(p,'EVALUATE');p.ctx('DEMO-B','B');self.next(p,'EVALUATE');p.ctx();r=self.next(p,'REPORT_C1');self.assertTrue(all(x['assessment']=='UNDETERMINED' for x in r['hypotheses']))
    def test_stale(self):p=self.case();p.cmd('begin');self.q(p,409,0)
    def test_unauth(self):p=self.case();self.assertEqual(self.c.get('/maintenance/incidents/'+p.iid+'/qualification?revision=0').status_code,401)
    def test_revoked(self):p=self.case();self.assertEqual(self.c.get('/maintenance/incidents/'+p.iid+'/qualification?revision=0',headers={'Authorization':'Bearer '+self.tokens['AUTHOR-A']}).status_code,401)
    def test_nonowner(self):p=self.case();t=self.s.provision('TEST-OTHER',['R-A'],['READ','CHECK']);self.assertEqual(self.c.get('/maintenance/incidents/'+p.iid+'/qualification?revision=0',headers={'Authorization':'Bearer '+t}).status_code,404)
    def test_readonly_no_mutation(self):p=self.case();p.qualify();before=p.read();self.q(p);self.q(p);self.assertEqual(p.read(),before);self.assertFalse(p.call('/workspace/incidents/'+p.iid+'/evidence')['evidence'])
    def test_history_exact(self):p=self.case();r=p.call('/maintenance/incidents/'+p.iid+'/history?revision=0&equipment=FIXTURE-A');self.assertEqual(r['matches'],2);self.assertFalse(r['training_asset_link']);self.assertEqual(r['verified_repairs'],0)
    def test_history_reason(self):r=self.history.search(reason='door problem');self.assertEqual(r['matches'],2);self.assertEqual({x['equipment'] for x in r['episodes']},{'FIXTURE-A','FIXTURE-C'});self.assertTrue(all(not x['resolution_verified'] for x in r['episodes']))
    def test_history_combined(self):r=self.history.search('FIXTURE-A','mechanical');self.assertEqual(r['matches'],1)
    def test_history_unknown(self):self.assertEqual(self.history.search('FIXTURE-UNKNOWN')['matches'],0)
    def test_history_empty_query(self):p=self.case();p.call('/maintenance/incidents/'+p.iid+'/history?revision=0&equipment=',status=422)
    def test_history_stale(self):p=self.case();p.cmd('begin');p.call('/maintenance/incidents/'+p.iid+'/history?revision=0',status=409)
    def test_history_no_evidence(self):p=self.case();p.qualify();p.call('/maintenance/incidents/'+p.iid+'/history?revision=2&reason=door');self.assertFalse(p.call('/workspace/incidents/'+p.iid+'/evidence')['evidence']);p.evaluate('ESCALATE')
    def test_history_not_loaded(self):self.assertEqual(History().summary()['status'],'NOT_LOADED')
    def test_static(self):self.assertIn('G6b2c / v0.7.5',self.c.get('/').text);self.assertIn('adaptive-report',self.c.get('/pcm.js').text);self.assertIn('default-src',self.c.get('/').headers['content-security-policy'])
if __name__=='__main__':unittest.main()
