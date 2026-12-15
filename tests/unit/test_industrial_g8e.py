import unittest
from fastapi.testclient import TestClient
from tools.industrial_knowledge_g8e import reason,knowledge
from packages.application.service import Rejection
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import PathRunner
from tools.release_g8e import seed_unified
from apps.api.pcm_8e import create_pcm_app
from packages.application.technical_memory_g8e import DOC, publication_body,seed_publication
from packages.application.technical_memory_diff import TechnicalMemory as OldMemory, seed_publication as seed_old
P,A,U='PRESENT','ABSENT_REPORTED','UNKNOWN'
def body(revision=0,**kw):
    return dict(revision=revision,family='ELEVATOR',observations=[dict(id='O'+str(i),question=k,value=v,origin='DOCUMENT_REPORT',reference='Compte rendu fictif : '+k) for i,(k,v) in enumerate(kw.items())])
def profile(r,k):return next(p for p in r['differentiation']['patterns'] if p['id']==k)
def q(r):return r['next']['question']['id']
DOOR=dict(safety=A,door=P,stop=A,level=A,obstruction=A,misalignment=A)
NOM=dict(safety=A,door=A,stop=A,level=A,power=A,noise=A,drive_heat=A)
class Reason(unittest.TestCase):
    def test_knowledge_refs(self):
        d,h=knowledge();self.assertEqual((len(d['questions']),len(d['patterns']),len(d['sources'])),(12,9,5));self.assertEqual(len(h),64)
        qs={x['id'] for x in d['questions']};self.assertEqual(len(qs),len(d['questions']))
        for p in d['patterns']:self.assertTrue(set(p['requires'])<=qs);self.assertIn(p['source'],d['sources'])
    def test_safety_first(self):self.assertEqual(q(reason(body())),'safety')
    def test_unknown_safety(self):self.assertEqual(reason(body(safety=U))['next']['kind'],'SAFETY_REVIEW')
    def test_heat_priority(self):self.assertEqual(reason(body(drive_heat=P))['next']['kind'],'SAFETY_REVIEW')
    def test_hazards_coexist(self):
        n=reason(body(safety=P,drive_heat=P,level=P))['next'];self.assertEqual(n['kind'],'SAFETY_REVIEW');self.assertIn('Danger',n['message']);self.assertIn('nivellement',n['message']);self.assertIn('entraînement',n['message'])
    def test_heat_conflict(self):
        b=body(safety=A,drive_heat=P);b['observations'].append(dict(b['observations'][-1],id='extra',value=A));r=reason(b);self.assertEqual(r['next']['kind'],'SAFETY_REVIEW');self.assertEqual(profile(r,'DRIVE_HEAT_REPORT')['status'],'CONFLICT')
    def test_door_followup(self):self.assertEqual(q(reason(body(**DOOR))),'door_duration')
    def test_door_duration_supported(self):
        r=reason(body(**DOOR,door_duration=P));self.assertEqual(profile(r,'DOOR_DURATION')['status'],'SUPPORTED_BY_REPORT');self.assertFalse(r['cause_confirmed']);self.assertEqual(profile(r,'DOOR_DURATION')['source_record']['published'],'2020-05-05')
    def test_door_duration_unknown(self):self.assertEqual(profile(reason(body(**DOOR,door_duration=U)),'DOOR_DURATION')['status'],'UNDETERMINED')
    def test_door_duration_not_alone(self):self.assertEqual(profile(reason(body(safety=A,door=A,door_duration=P)),'DOOR_DURATION')['status'],'NOT_MATCHING_REPORT')
    def test_documents_conditional(self):
        b={**DOOR,'door_duration':U,'power':A,'noise':A,'drive_heat':A};self.assertEqual(q(reason(body(**b))),'fault_log');self.assertEqual(q(reason(body(**b,fault_log=U))),'prior_record');self.assertEqual(reason(body(**b,fault_log=U,prior_record=A))['next']['kind'],'TECHNICAL_REVIEW')
    def test_no_irrelevant_door_or_documents(self):self.assertEqual(reason(body(**NOM))['next']['kind'],'TECHNICAL_REVIEW')
    def test_unknown_document_not_absent(self):
        r=reason(body(**NOM,fault_log=U));self.assertEqual(r['handoff']['documents'][0]['status'],'UNKNOWN');self.assertIn({'id':'fault_log','label':'Journal de défauts','answered':True},r['handoff']['unknown_fields'])
    def test_document_provenance(self):
        r=reason(body(**NOM,fault_log=P));d=r['handoff']['documents'][0];self.assertEqual(d['report_ids'],['O7']);self.assertEqual(d['source_record']['publisher'],'KONE');self.assertFalse(r['handoff']['transmitted'])
    def test_document_conflict(self):
        b=body(**NOM,fault_log=P);b['observations'].append(dict(b['observations'][-1],id='x',value=A));r=reason(b);self.assertEqual(r['next']['kind'],'REVIEW_CONFLICT');self.assertEqual(r['handoff']['documents'][0]['status'],'CONFLICT')
    def test_no_authority(self):
        r=reason(body(**NOM));self.assertFalse(r['evidence_written']);self.assertFalse(r['operational_authorization']);self.assertFalse(r['handoff']['physical_safety_verified']);self.assertFalse(r['handoff']['g2_evidence'])
    def test_invalid_input(self):
        with self.assertRaises(Rejection):reason(body(arbitrary=P))
    def test_handoff_ref_integrity(self):
        b=body(**DOOR,door_duration=P);r=reason(b);ids={x['id'] for x in b['observations']}
        for p in r['handoff']['supported_profiles']:self.assertTrue(set(p['report_ids'])<=ids);self.assertIn('url',p['source_record'])
    def test_catalog_text(self):
        t=publication_body();self.assertEqual(t['version_number'],2);self.assertIn('Échauffement',t['text']);self.assertIn(knowledge()[1],t['text']);self.assertTrue(t['synthetic_only'])
class Integration(unittest.TestCase):
    def setUp(self):
        ctx=demo();self.s,self.t=ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)
        self.app=create_pcm_app(self.s);self.c=TestClient(self.app);self.addCleanup(self.c.close)
        self.token=seed_unified(self.s,self.app,self.t);self.p=PathRunner(self.c,self.token,'LAB-01');self.path='/maintenance/incidents/LAB-01';self.p.qualify()
    def preview(self,**kw):return self.p.call(self.path+'/technical-review',body(self.p.rev,**kw))
    def payload(self,**kw):
        b=body(self.p.rev,**kw);r=self.p.call(self.path+'/technical-review',b);return dict(b,binding=r['binding'],expected_head=r['head'],reason='Recette formation')
    def save(self,**kw):return self.p.call(self.path+'/technical-memory',self.payload(**kw),201)
    def view(self):return self.p.call(self.path+'/technical-memory?revision='+str(self.p.rev))
    def notice(self):return self.p.call(self.path+'/safety-notice?revision='+str(self.p.rev))
    def test_binding_v2(self):self.assertEqual(self.preview()['binding']['publication_id'],DOC+'-v2')
    def test_save_without_g2(self):
        before=self.p.read();r=self.save(**DOOR,door_duration=P,fault_log=P,prior_record=U);self.assertEqual(r['assessment']['handoff'],self.view()['records'][0]['assessment']['handoff']);self.assertEqual(before,self.p.read());self.assertEqual(self.p.call('/workspace/incidents/LAB-01/evidence')['evidence'],[])
    def test_save_stale_head(self):
        b=self.payload(safety=U);self.p.call(self.path+'/technical-memory',b,201);self.p.call(self.path+'/technical-memory',b,409)
    def test_payload_injection(self):
        b=self.payload(safety=U);b['handoff']={'operational_authorization':True};self.p.call(self.path+'/technical-memory',b,422)
    def test_context_restriction(self):
        self.save(drive_heat=P);self.p.ctx('DEMO-B','B');self.assertIsNone(self.view()['binding']);self.p.call(self.path+'/technical-review',body(self.p.rev,safety=A),409);self.assertEqual(self.notice()['status'],'REVIEW_REQUIRED');self.assertFalse(self.view()['records'][0]['current'])
    def test_old_alert_after_closure(self):
        self.save(drive_heat=P);self.p.obs('C1');self.p.check();self.p.guide();self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED');self.assertEqual(self.notice()['status'],'REVIEW_REQUIRED');self.assertFalse(self.notice()['physical_safety_verified'])
    def test_publication_withdrawn(self):
        self.save(safety=U);self.app.state.information.action(self.s.provision('PUBLISHER-A',['R-A'],['READ','PUBLISH']),DOC+'-v2','withdraw',{'expected_revision':3,'reason':'Formation'});self.assertIsNone(self.view()['binding']);self.p.call(self.path+'/technical-review',body(self.p.rev,safety=A),409);self.assertEqual(self.notice()['status'],'REVIEW_REQUIRED')
    def test_catalog_isolation(self):self.assertEqual(self.p.call('/ai/retrieval?q='+DOC+'-v2')['hits'],[])
    def test_denied_other_actor(self):
        t=self.s.provision('OTHER-A',['R-A'],['READ','CHECK']);p=PathRunner(self.c,t,'LAB-01');p.call(self.path+'/technical-memory?revision='+str(self.p.rev),status=404)
    def test_static(self):self.assertIn('0.8.8',self.c.get('/').text);self.assertIn('Dossier pour le spécialiste (informatif)',self.c.get('/pcm.js').text)
    def test_superseded_v1(self):
        with self.s.db.transaction() as c:rows=self.app.state.information.rows(c,DOC)
        self.assertEqual([x['status'] for x in rows],['SUPERSEDED','PUBLISHED'])
class Migration(unittest.TestCase):
    def test_old_record_is_historical_and_alert_remains(self):
        from tools.maintenance_g6b2b import seed
        with demo() as (s,t):
            app=create_pcm_app(s);info=app.state.information;seed_old(info,t);token=seed(s,app,t)
            with TestClient(app) as c:
                p=PathRunner(c,token,'LAB-01');p.qualify();old=OldMemory(s,info);b=body(p.rev,safety=U);r=old.evaluate(token,'LAB-01',b);old.evaluate(token,'LAB-01',dict(b,binding=r['binding'],expected_head=r['head'],reason='Ancienne synthèse'),save=True)
                roles={'AUTHOR-A':'AUTHOR','APPROVER-A':'APPROVE','PUBLISHER-A':'PUBLISH'};fresh={a:s.provision(a,['R-A'],['READ',g]) for a,g in roles.items()};seed_publication(info,fresh);view=app.state.technical_memory.view(token,'LAB-01',p.rev);self.assertEqual(len(view['records']),1);self.assertFalse(view['records'][0]['current']);self.assertEqual(view['records'][0]['binding']['publication_id'],DOC+'-v1');self.assertEqual(p.call('/maintenance/incidents/LAB-01/safety-notice?revision='+str(p.rev))['status'],'REVIEW_REQUIRED')
