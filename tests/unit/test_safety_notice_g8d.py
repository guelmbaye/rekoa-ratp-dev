import unittest,uuid
from fastapi.testclient import TestClient
from apps.api.pcm_8d import create_pcm_app
from tools.release_g8d import seed_unified
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import PathRunner

class SafetyNotice(unittest.TestCase):
    def setUp(self):
        ctx=demo();self.s,self.t=ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)
        self.app=create_pcm_app(self.s);token=seed_unified(self.s,self.app,self.t);self.c=TestClient(self.app);self.addCleanup(self.c.close)
        self.p=PathRunner(self.c,token,'LAB-01');self.path='/maintenance/incidents/LAB-01';self.p.qualify()
    def notice(self,status=200):return self.p.call(self.path+'/safety-notice?revision='+str(self.p.rev),status=status)
    def save(self,value='UNKNOWN'):
        b={'revision':self.p.rev,'family':'ELEVATOR','observations':[{'id':'O1','question':'safety','value':value,'origin':'DOCUMENT_REPORT','reference':'Compte rendu fictif'}]}
        r=self.p.call(self.path+'/technical-review',b);self.p.call(self.path+'/technical-memory',{**b,'binding':r['binding'],'expected_head':r['head'],'reason':'Recette de formation'},201)
    def test_empty_not_clearance(self):
        x=self.notice();self.assertEqual(x['status'],'NO_VISIBLE_SAVED_ALERT');self.assertFalse(x['physical_safety_verified']);self.assertFalse(x['clearance_supported'])
    def test_saved_alert(self):
        self.save();x=self.notice();self.assertEqual(x['status'],'REVIEW_REQUIRED');self.assertEqual(len(x['alerts']),1);self.assertFalse(x['operational_authorization']);self.assertTrue(x['alerts'][0]['current']);self.assertEqual(self.p.call('/workspace/incidents/LAB-01/evidence')['evidence'],[])
    def test_documentary_closure_does_not_clear(self):
        self.save();self.p.obs('C1');self.p.check();self.p.guide();self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED');x=self.notice();self.assertEqual(x['status'],'REVIEW_REQUIRED');self.assertFalse(x['alerts'][0]['current']);self.assertFalse(x['physical_safety_verified'])
    def test_later_absence_does_not_clear(self):
        self.save();self.save('ABSENT_REPORTED');self.assertEqual(len(self.notice()['alerts']),1)
    def test_context_change_historical(self):
        self.save();self.p.ctx('DEMO-B','B');x=self.notice();self.assertEqual(x['status'],'REVIEW_REQUIRED');self.assertEqual(x['alerts'][0]['asset_id'],'DEMO-A');self.assertFalse(x['alerts'][0]['current'])
    def test_stale_denied(self):self.p.call(self.path+'/safety-notice?revision=0',status=409)
    def test_unauthenticated_denied(self):self.assertEqual(self.c.get(self.path+'/safety-notice?revision=0').status_code,401)
    def test_foreign_denied(self):
        t=self.s.provision('OTHER-A',['R-A'],['READ','CHECK']);p=PathRunner(self.c,t,'LAB-01');p.call(self.path+'/safety-notice?revision='+str(self.p.rev),status=404)
    def test_integrity(self):
        self.save();m=self.app.state.technical_memory
        with self.s.db.transaction() as c:m.q(c,'UPDATE technical_assessments SET digest=? WHERE incident_id=?','bad','LAB-01')
        self.notice(503)
