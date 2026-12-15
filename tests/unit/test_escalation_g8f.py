import unittest
from fastapi.testclient import TestClient
from tools.demo_g8f import demo
from tools.release_g8f import seed_unified
from tools.maintenance_g6b2b import PathRunner
from apps.api.pcm_8f import create_pcm_app
from tests.unit.test_industrial_g8e import body,P,A,U,DOOR
from packages.contracts.validation import canonical_digest
from packages.application.technical_memory_g8e import DOC

class Escalation(unittest.TestCase):
    def setUp(self):
        ctx=demo();self.s,self.t=ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)
        self.app=create_pcm_app(self.s);self.c=TestClient(self.app);self.addCleanup(self.c.close)
        self.token=seed_unified(self.s,self.app,self.t);self.p=PathRunner(self.c,self.token,'LAB-01');self.p.qualify()
        self.w='/workspace/incidents/LAB-01/';self.m='/maintenance/incidents/LAB-01/'
    def save(self,**kw):
        b=body(self.p.rev,**kw);r=self.p.call(self.m+'technical-review',b)
        return self.p.call(self.m+'technical-memory',dict(b,binding=r['binding'],expected_head=r['head'],reason='Recette G8f'),201)
    def prepare(self,issue='ESCALATE'):
        d=self.p.evaluate(issue);self.p.cmd('escalations',decision_id=d['decision_id']);return self.preview()
    def payload(self):return dict(expected_revision=self.p.rev,target_role='R-A')
    def preview(self,status=200):return self.p.call(self.w+'transfer-preview',self.payload(),status)
    def transfer(self,r,status=200,**kw):return self.p.call(self.w+'transfer',dict(self.payload(),dossier_digest=r['dossier_digest'],attested=True)|kw,status)
    def export(self,r,status=200):return self.p.call(self.w+'escalation-export',dict(self.payload(),dossier_digest=r['dossier_digest']),status)
    def test_packet_attribution_and_no_authority(self):
        a=self.save(**DOOR,door_duration=P,fault_log=P,prior_record=U);r=self.prepare();d=r['dossier'];t=d['technical_report']['assessment'];self.assertEqual(t['digest'],a['digest']);self.assertEqual(t['observations'],a['assessment']['observations']);self.assertEqual(t['handoff'],a['assessment']['handoff']);self.assertFalse(d['cause_confirmed']);self.assertFalse(d['operational_authorization']);self.assertFalse(d['physical_safety_verified']);self.assertEqual(d['confirmed_documentary_evidence'],[]);self.assertEqual(r['dossier_digest'],canonical_digest(d));self.assertEqual(r,self.preview())
    def test_no_technical_record(self):
        d=self.prepare()['dossier'];self.assertIsNone(d['technical_report']['assessment']);self.assertEqual(d['history']['status'],'NOT_AUTOMATICALLY_LINKED')
    def test_conflict_and_unknown(self):
        b=body(self.p.rev,safety=A,door=P);b['observations'].append(dict(b['observations'][-1],id='extra',value=A));r=self.p.call(self.m+'technical-review',b);self.p.call(self.m+'technical-memory',dict(b,binding=r['binding'],expected_head=r['head'],reason='Contradiction'),201);h=self.prepare()['dossier']['technical_report']['assessment']['handoff'];self.assertIn('door',[x['id'] for x in h['conflicting_fields']]);self.assertIn('fault_log',[x['id'] for x in h['unknown_fields']])
    def test_context_aba(self):
        self.save(safety=U);self.p.ctx('DEMO-B','B');self.p.ctx();d=self.prepare()['dossier'];self.assertIsNone(d['technical_report']['assessment']);self.assertEqual(len(d['safety_notices']),1);self.assertFalse(d['safety_notices'][0]['current_for_packet'])
    def test_no_preparation(self):self.preview(409)
    def test_confirmation_and_export(self):
        self.save(safety=U);r=self.prepare();e=self.export(r);self.assertEqual(e['sha256'],r['dossier_digest']);self.assertEqual(e['data'],r['dossier']);self.assertFalse(e['delivery_verified']);self.assertEqual(self.p.read()['state'],'QUALIFYING');self.transfer(r,422,attested=False);t=self.transfer(r);self.assertEqual(t['state'],'ESCALATED');self.assertFalse(t['delivery_verified'])
    def test_export_grant(self):
        r=self.prepare();self.s.grant('LAB-01','AGENT-A','EXPORT',False);self.export(r,403)
    def test_wrong_role_and_other_actor(self):
        self.prepare();self.p.call(self.w+'transfer-preview',dict(self.payload(),target_role='R-B'),403);other=PathRunner(self.c,self.s.provision('LECTEUR-A',['R-A'],['READ']),'LAB-01');other.call(self.w+'transfer-preview',self.payload(),403);t=self.s.provision('OTHER-A',['R-A'],['READ','CHECK']);PathRunner(self.c,t,'LAB-01').call(self.w+'transfer-preview',self.payload(),404)
    def test_stale_context(self):
        r=self.prepare();old=self.payload();self.p.ctx('DEMO-B','B');self.p.call(self.w+'transfer',dict(old,dossier_digest=r['dossier_digest'],attested=True),409)
    def test_withdrawal_invalidates_packet(self):
        self.save(safety=U);r=self.prepare();self.app.state.information.action(self.s.provision('PUBLISHER-A',['R-A'],['READ','PUBLISH']),DOC+'-v2','withdraw',{'expected_revision':3,'reason':'Formation'});new=self.preview();self.assertIsNone(new['dossier']['technical_report']['assessment']);self.assertNotEqual(new['dossier_digest'],r['dossier_digest']);self.transfer(r,409)
    def test_no_caller_packet_injection(self):
        r=self.prepare();self.transfer(r,422,dossier={'operational_authorization':True});self.transfer(r,409,dossier_digest='bad')
    def test_confirmed_evidence_separate(self):
        self.p.obs('C1');self.p.check(False);self.save(safety=U);r=self.prepare('BLOCKED');d=r['dossier'];self.assertTrue(any(x['code']=='C2' and x['value'] is False for x in d['confirmed_documentary_evidence']));self.assertEqual(len(d['documentary_checks']),1)
    def test_static(self):
        self.assertIn('0.8.9',self.c.get('/').text);self.assertIn('Dossier de reprise spécialiste',self.c.get('/pcm.js').text)
