import csv,tempfile,unittest,uuid
from pathlib import Path
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed,PathRunner
from tools.adaptive_g6b2c import History
from tools.industrial_g6b2d import history_mentions,knowledge
from apps.api.pcm_6b2d import create_pcm_app

class Industrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=demo();cls.s,cls.tokens=cls.ctx.__enter__();cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name)/'fixture.csv'
        with p.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(['row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return']);w.writerows([
            ['1','2026-10-01T12:00:00','added','FIXTURE-A','2026-10-01','Power Issue; Under Investigation','false',''],
            ['2','2026-10-01T13:00:00','removed','FIXTURE-A','2026-10-01','Power Issue','false',''],
            ['3','2026-10-02T12:00:00','added','FIXTURE-A','2026-10-02','Door problem','false',''],
            ['4','2026-10-02T12:00:00','added','FIXTURE-B','2026-10-02','Repair','false','']])
        cls.history=History(p);cls.app=create_pcm_app(cls.s,cls.history);cls.t=seed(cls.s,cls.app,cls.tokens);cls.c=TestClient(cls.app)
    @classmethod
    def tearDownClass(cls):cls.c.close();cls.tmp.cleanup();cls.ctx.__exit__(None,None,None)
    def case(self):
        iid='TECH-'+uuid.uuid4().hex;self.s.create(self.t,'CREATE-'+iid,{'incident_id':iid,'report':'Exercice fictif : ascenseur indisponible.'});return PathRunner(self.c,self.t,iid)
    def row(self,q,v='PRESENT',**kw):return {'id':uuid.uuid4().hex,'question':q,'value':v,'origin':'TECHNICIAN_REPORT','reference':'Compte rendu de formation '+q,**kw}
    def safe(self):return self.row('safety','ABSENT_REPORTED')
    def body(self,p,*rows):return {'revision':p.rev,'family':'ELEVATOR','observations':list(rows)}
    def review(self,p,*rows,status=200):return p.call('/maintenance/incidents/'+p.iid+'/technical-review',self.body(p,*rows),status)
    def test_initial(self):r=self.review(self.case());self.assertEqual(r['next']['question']['id'],'safety');self.assertFalse(r['cause_confirmed']);self.assertEqual(len(r['hypotheses']),5)
    def test_safety_reported(self):self.assertEqual(self.review(self.case(),self.row('safety'))['next']['kind'],'SAFETY_REVIEW')
    def test_safety_unknown(self):self.assertEqual(self.review(self.case(),self.row('safety','UNKNOWN'))['next']['kind'],'SAFETY_REVIEW')
    def test_safety_conflict(self):self.assertEqual(self.review(self.case(),self.safe(),self.row('safety'))['next']['kind'],'SAFETY_REVIEW')
    def test_door_question(self):self.assertEqual(self.review(self.case(),self.safe())['next']['question']['id'],'door')
    def test_adaptive_stop(self):r=self.review(self.case(),self.safe(),self.row('door'));self.assertEqual(r['next']['question']['id'],'stop');self.assertEqual(r['hypotheses'][0]['id'],'DOOR');self.assertEqual(r['hypotheses'][0]['status'],'SUPPORTED_BY_REPORT')
    def test_level_escalation(self):self.assertEqual(self.review(self.case(),self.safe(),self.row('level'))['next']['kind'],'SAFETY_REVIEW')
    def test_stop_escalation(self):self.assertEqual(self.review(self.case(),self.safe(),self.row('stop'))['next']['kind'],'SAFETY_REVIEW')
    def test_unknown_advances(self):r=self.review(self.case(),self.safe(),self.row('door','UNKNOWN'));self.assertEqual(r['next']['question']['id'],'power');self.assertEqual(r['states']['door'],'UNKNOWN')
    def test_no_exclusion(self):r=self.review(self.case(),self.safe(),self.row('door','ABSENT_REPORTED'));h=next(x for x in r['hypotheses'] if x['id']=='DOOR');self.assertEqual(h['status'],'NOT_REPORTED_PRESENT');self.assertFalse(r['cause_confirmed'])
    def test_conflict(self):r=self.review(self.case(),self.safe(),self.row('power'),self.row('power','ABSENT_REPORTED'));self.assertEqual(r['next']['kind'],'REVIEW_CONFLICT');self.assertEqual(r['hypotheses'][0]['status'],'CONFLICT')
    def test_completed(self):r=self.review(self.case(),self.safe(),*[self.row(x,'UNKNOWN') for x in ('door','power','noise','level','stop')]);self.assertEqual(r['next']['kind'],'TECHNICAL_REVIEW');self.assertFalse(r['operational_authorization'])
    def test_source_and_report(self):x=self.row('power');r=self.review(self.case(),self.safe(),x);h=next(a for a in r['hypotheses'] if a['id']=='POWER');self.assertEqual(h['report_ids'],[x['id']]);self.assertEqual(h['source_record']['publisher'],'Otis UK');self.assertEqual(r['knowledge_sha256'],knowledge()[1]);self.assertEqual(r['observations'][1],x)
    def test_invalid_origin(self):self.review(self.case(),self.row('door',origin='PUBLIC_HISTORY'),status=422)
    def test_invalid_code(self):self.review(self.case(),self.row('C1'),status=422)
    def test_missing_reference(self):self.review(self.case(),self.row('door',reference=''),status=422)
    def test_duplicate(self):x=self.row('door');self.review(self.case(),x,x,status=422)
    def test_invalid_family(self):p=self.case();p.call('/maintenance/incidents/'+p.iid+'/technical-review',self.body(p)|{'family':'OTHER'},422)
    def test_stale_revision(self):p=self.case();b=self.body(p);p.qualify();p.call('/maintenance/incidents/'+p.iid+'/technical-review',b,409)
    def test_no_write_or_authority(self):p=self.case();p.qualify();before=p.read();r=self.review(p,self.safe(),self.row('door'));self.assertFalse(r['evidence_written']);self.assertEqual(p.read(),before);self.assertFalse(p.call('/workspace/incidents/'+p.iid+'/evidence')['evidence']);p.evaluate('ESCALATE')
    def test_unauth(self):p=self.case();self.assertEqual(self.c.post('/maintenance/incidents/'+p.iid+'/technical-review',json=self.body(p)).status_code,401)
    def test_other_owner(self):p=self.case();t=self.s.provision('OTHER-'+uuid.uuid4().hex,['R-A'],['READ','CHECK']);self.assertEqual(self.c.post('/maintenance/incidents/'+p.iid+'/technical-review',headers={'Authorization':'Bearer '+t},json=self.body(p)).status_code,404)
    def test_history_mentions(self):p=self.case();r=p.call('/maintenance/incidents/'+p.iid+'/history-mentions?revision=0');self.assertEqual(r['mention_counts'],{'POWER':1,'INVESTIGATION':1,'DOOR':1});self.assertEqual(r['unclassified'],1);self.assertEqual(r['verified_repairs'],0);self.assertTrue(r['nonexclusive'])
    def test_history_no_csv(self):self.assertEqual(history_mentions(History())['status'],'NOT_LOADED')
    def test_static(self):self.assertIn('G6b2d / v0.7.6',self.c.get('/').text);self.assertIn('technical-review',self.c.get('/pcm.js').text);self.assertIn('default-src',self.c.get('/').headers['content-security-policy'])
if __name__=='__main__':unittest.main()
