import unittest,uuid,copy
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import PathRunner
from apps.api.pcm_6b2e import create_pcm_app
from packages.application.technical_memory import seed_publication,publication_body,DOC

class TechnicalMemoryTests(unittest.TestCase):
    def setUp(self):
        self.ctx=demo();self.s,self.t=self.ctx.__enter__();self.app=create_pcm_app(self.s);self.info=self.app.state.information;self.m=self.app.state.technical_memory;self.c=TestClient(self.app);self.addCleanup(self.ctx.__exit__,None,None,None);self.addCleanup(self.c.close)
        self.iid='TECH-'+uuid.uuid4().hex;self.s.create(self.t['AGENT-A'],'CREATE-'+self.iid,{'incident_id':self.iid,'report':'EXERCICE FICTIF. Ascenseur indisponible.'});self.p=PathRunner(self.c,self.t['AGENT-A'],self.iid);self.path='/maintenance/incidents/'+self.iid
        self.v=seed_publication(self.info,self.t)
    def body(self):return dict(revision=self.p.rev,family='ELEVATOR',observations=[dict(id='O1',question='safety',value='ABSENT_REPORTED',origin='TECHNICIAN_REPORT',reference='Exercice : absence explicitement rapportée.'),dict(id='O2',question='door',value='PRESENT',origin='OPERATOR_REPORT',reference='Exercice : anomalie rapportée.')])
    def preview(self,body=None):return self.p.call(self.path+'/technical-review',body or self.body())
    def view(self):return self.p.call(self.path+'/technical-memory?revision='+str(self.p.rev))
    def payload(self):
        b=self.body();r=self.preview(b);return dict(b,binding=r['binding'],expected_head=r['head'],reason='Conserver les déclarations de formation')
    def save(self,body=None,status=201):return self.p.call(self.path+'/technical-memory',body or self.payload(),status)
    def action(self,vid,action,role,rev):return self.info.action(self.t[role],vid,action,{'expected_revision':rev,'reason':'Revue de formation'})
    def replacement(self,change=False):
        b=publication_body(2)
        if change:b['text']+='\nTexte modifié.'
        v=self.info.create(self.t['AUTHOR-A'],b)
        for rev,(act,role) in enumerate([('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A')]):v=self.action(v['version_id'],act,role,rev)
        return v
    def test_publication_binding(self):
        r=self.preview();self.assertEqual(r['binding']['publication_id'],DOC+'-v1');self.assertEqual(r['binding']['publication_revision'],3);self.assertFalse(r['operational_authorization'])
    def test_preview_no_write(self):self.preview();self.assertEqual(self.view()['records'],[])
    def test_save_and_reopen(self):
        r=self.save();v=self.view();self.assertEqual(v['head'],r['digest']);self.assertTrue(v['records'][0]['current']);self.assertEqual(v['records'][0]['assessment']['observations'],self.body()['observations']);self.assertFalse(r['assessment']['evidence_written'])
    def test_no_operational_mutation(self):
        a=self.p.read();self.save();self.assertEqual(self.p.read(),a);self.assertEqual(self.p.call('/workspace/incidents/'+self.iid+'/evidence')['evidence'],[])
    def test_explicit_reason(self):
        x=self.payload();x['reason']=' ';self.save(x,422);self.assertEqual(self.view()['records'],[])
    def test_empty_not_saved(self):
        x=self.payload();x['observations']=[];self.save(x,422)
    def test_binding_tamper(self):
        x=self.payload();x['binding']['publication_digest']='0'*64;self.save(x,409);self.assertEqual(self.view()['records'],[])
    def test_head_conflict(self):
        x=self.payload();self.save(x);self.save(x,409);self.assertEqual(len(self.view()['records']),1)
    def test_append_history(self):
        a=self.save();b=self.save();v=self.view()['records'];self.assertEqual(b['previous_digest'],a['digest']);self.assertEqual([r['current'] for r in v],[False,True]);self.assertEqual(v[0]['assessment'],a['assessment'])
    def test_revision_invalidates(self):
        self.save();old=self.payload();self.p.cmd('begin');self.assertFalse(self.view()['records'][0]['current']);self.save(old,409)
    def test_aba_invalidates(self):
        self.p.qualify();self.save();self.p.ctx('DEMO-B','B');self.p.ctx();self.assertFalse(self.view()['records'][0]['current'])
    def test_withdraw_blocks(self):
        self.save();old=self.payload();self.action(self.v['version_id'],'withdraw','PUBLISHER-A',3);self.assertIsNone(self.view()['binding']);self.assertFalse(self.view()['records'][0]['current']);self.save(old,409);self.p.call(self.path+'/technical-review',self.body(),409)
    def test_republication_same_model(self):
        self.save();old=self.payload();v=self.replacement();self.assertEqual(self.preview()['binding']['publication_id'],v['version_id']);self.assertFalse(self.view()['records'][0]['current']);self.save(old,409)
    def test_changed_publication_not_executable(self):
        self.replacement(True);self.assertIsNone(self.view()['binding']);self.p.call(self.path+'/technical-review',self.body(),409)
    def test_foreign_owner_denied(self):
        t=self.s.provision('OTHER-A',['R-A'],['READ','CHECK']);p=PathRunner(self.c,t,self.iid);p.call(self.path+'/technical-memory?revision=0',status=404);p.call(self.path+'/technical-review',self.body(),404)
    def test_read_only_cannot_write(self):
        p=PathRunner(self.c,self.t['LECTEUR-A'],self.iid);p.call(self.path+'/technical-memory',self.payload(),403)
    def test_unauthenticated(self):self.assertEqual(self.c.get(self.path+'/technical-memory?revision=0').status_code,401)
    def test_revoked(self):
        self.s.revoke('AGENT-A');self.p.call(self.path+'/technical-memory?revision=0',status=401)
    def test_tamper_detected(self):
        self.save()
        with self.s.db.transaction() as c:self.m.q(c,'UPDATE technical_assessments SET digest=? WHERE incident_id=?','bad',self.iid)
        self.p.call(self.path+'/technical-memory?revision=0',status=503)
    def test_separate_from_g2(self):
        self.p.qualify();self.save();d=self.p.evaluate('ESCALATE');self.assertIsNone(d['next_check_id'])
    def test_g2_guidance_unchanged(self):
        self.p.qualify();self.save();self.p.obs('C1');self.p.check();self.p.guide();self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED');self.assertFalse(self.view()['records'][0]['current'])
    def test_safety_not_authorized(self):
        b=self.body();b['observations'][0]['value']='PRESENT';r=self.preview(b);self.assertEqual(r['next']['kind'],'SAFETY_REVIEW');self.assertFalse(r['operational_authorization'])
    def test_catalog_boundary(self):
        r=self.p.call('/ai/retrieval?q='+DOC+'-v1');self.assertEqual(r['hits'],[])
    def test_static_controls(self):
        j=self.c.get('/pcm.js').text;self.assertIn('Enregistrer la synthèse attribuée',j);self.assertIn('Historique — à réexaminer',j);self.assertIn('0.7.7',self.c.get('/').text)
