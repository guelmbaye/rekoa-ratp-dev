import unittest
from fastapi.testclient import TestClient
from apps.api.pcm_9a import create_pcm_app,STATIC
from apps.api.pcm_8g import create_pcm_app as prior
from tools.demo_g8g import demo
from tools.release_g8g import seed_unified,seed_escalator
from tools.maintenance_g6b2b import PathRunner
from tests.unit.test_equipment_g8g import body

class Demo(unittest.TestCase):
    def setUp(self):
        cm=demo();self.s,t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None)
        self.app=create_pcm_app(self.s);self.a=seed_unified(self.s,self.app,t);self.b=seed_escalator(self.s,self.app)
        self.c=TestClient(self.app);self.addCleanup(self.c.close)
    def get(self,token):
        r=self.c.get('/workspace/demo-status',headers={'Authorization':'Bearer '+token});self.assertEqual(r.status_code,200);return r.json()
    def test_assets(self):
        for path in ('/','/pcm.js','/pcm.css'):
            r=self.c.get(path);self.assertEqual(r.status_code,200);self.assertIn("connect-src 'self'",r.headers['content-security-policy']);self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertIn('v0.9.0',self.c.get('/').text);self.assertIn('case-status-9a',self.c.get('/').text);self.assertIn('Remise en service non attestée',self.c.get('/pcm.js').text)
    def test_routes(self):
        before=prior(self.s).openapi()['paths'];after=self.app.openapi()['paths'];self.assertEqual(set(after)-set(before),{'/workspace/demo-status'});self.assertEqual({k:after[k] for k in before},before)
    def test_auth(self):
        self.assertEqual(self.c.get('/workspace/demo-status').status_code,401);self.assertEqual(self.c.get('/workspace/demo-status',headers={'Authorization':'Bearer invalid'}).status_code,401)
    def test_isolation_and_unknown(self):
        a=self.get(self.a);b=self.get(self.b);self.assertEqual([x['incident_id'] for x in b['incidents']],['LAB-ESC-01']);self.assertNotIn('LAB-ESC-01',[x['incident_id'] for x in a['incidents']]);self.assertFalse(b['operational_authorization']);self.assertFalse(b['snapshot_atomic']);self.assertEqual(b['incidents'][0]['safety_status'],'NO_VISIBLE_SAVED_ALERT');self.assertFalse(b['incidents'][0]['physical_safety_verified']);self.assertFalse(b['incidents'][0]['return_to_service_verified'])
        self.s.grant('LAB-ESC-01','AGENT-A','SUMMARY');row=next(x for x in self.get(self.a)['incidents'] if x['incident_id']=='LAB-ESC-01');self.assertEqual(row['safety_status'],'NOT_VISIBLE_OR_STALE')
    def test_alert_after_documentary_closure(self):
        p=PathRunner(self.c,self.a,'LAB-01');p.qualify();m='/maintenance/incidents/LAB-01/';b=body(p.rev,family='ELEVATOR',safety='UNKNOWN');r=p.call(m+'technical-review',b);p.call(m+'technical-memory',dict(b,binding=r['binding'],expected_head=r['head'],reason='Exercice'),201)
        p.obs('C1');p.check();p.guide();p.outcome();before=p.read();row=next(x for x in self.get(self.a)['incidents'] if x['incident_id']=='LAB-01');self.assertEqual(row['documentary_state'],'RESOLVED_VERIFIED');self.assertEqual(row['safety_status'],'REVIEW_REQUIRED');self.assertFalse(row['physical_safety_verified']);self.assertFalse(row['return_to_service_verified']);self.assertEqual(before,p.read())
    def test_stale_and_revocation(self):
        from unittest.mock import patch
        from packages.application.service import Rejection
        with patch.object(self.app.state.technical_memory,'view',side_effect=Rejection(409,'STALE_REVISION')):
            self.assertEqual(self.get(self.b)['incidents'][0]['safety_status'],'NOT_VISIBLE_OR_STALE')
        self.s.revoke('AGENT-B');self.assertEqual(self.c.get('/workspace/demo-status',headers={'Authorization':'Bearer '+self.b}).status_code,401)
