import unittest,uuid
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import PathRunner
from apps.api.pcm_6b2f import create_pcm_app
from packages.application.technical_memory_diff import seed_publication,publication_body,DOC
from tools.differentiation_g6b2f import reason
from tools.compare_differentiation_g6b2f import compare,A,P,U

def body(**values):return dict(revision=0,family='ELEVATOR',observations=[dict(id='O'+str(i),question=k,value=v,origin='DOCUMENT_REPORT',reference='Rapport fictif') for i,(k,v) in enumerate(values.items())])
def state(r,k):return next(p for p in r['differentiation']['patterns'] if p['id']==k)
class DifferentiationTests(unittest.TestCase):
    def test_safety_first(self):self.assertEqual(reason(body())['next']['question']['id'],'safety')
    def test_safety_present(self):self.assertEqual(reason(body(safety=P,door=P))['next']['kind'],'SAFETY_REVIEW')
    def test_safety_unknown(self):self.assertEqual(reason(body(safety=U))['next']['kind'],'SAFETY_REVIEW')
    def test_known_danger_before_safety_question(self):self.assertEqual(reason(body(level=P))['next']['kind'],'SAFETY_REVIEW')
    def test_priority_stop(self):self.assertEqual(reason(body(safety=A,door=P))['next']['question']['id'],'stop')
    def test_priority_level(self):self.assertEqual(reason(body(safety=A,door=P,stop=A))['next']['question']['id'],'level')
    def test_discriminating_question(self):
        r=reason(body(safety=A,door=P,stop=A,level=A));self.assertIn(r['next']['question']['id'],('obstruction','misalignment'));self.assertEqual(r['differentiation']['selection']['opposite_pattern_pairs'],1)
    def test_obstacle_report(self):
        p=state(reason(body(safety=A,door=P,obstruction=P)),'DOOR_OBSTRUCTION');self.assertEqual(p['status'],'SUPPORTED_BY_REPORT');self.assertEqual(p['supporting_ids'],['O1','O2'])
    def test_alignment_report(self):self.assertEqual(state(reason(body(safety=A,door=P,misalignment=P)),'DOOR_ALIGNMENT')['status'],'SUPPORTED_BY_REPORT')
    def test_multiple_patterns(self):
        r=reason(body(safety=A,door=P,obstruction=P,misalignment=P,power=P));self.assertEqual(sum(p['status']=='SUPPORTED_BY_REPORT' for p in r['differentiation']['patterns']),3);self.assertFalse(r['cause_confirmed'])
    def test_unknown_not_negative(self):self.assertEqual(state(reason(body(safety=A,door=P,obstruction=U)),'DOOR_OBSTRUCTION')['status'],'UNDETERMINED')
    def test_absence_only_pattern(self):
        r=reason(body(safety=A,door=P,obstruction=A,misalignment=A));self.assertEqual(state(r,'DOOR_UNSPECIFIED')['status'],'SUPPORTED_BY_REPORT');self.assertEqual(state(r,'DOOR_OBSTRUCTION')['status'],'NOT_MATCHING_REPORT');self.assertFalse(r['cause_confirmed'])
    def test_conflict(self):
        b=body(safety=A,door=P,obstruction=A);b['observations'].append(dict(b['observations'][-1],id='extra',value=P));r=reason(b);self.assertEqual(r['next']['kind'],'REVIEW_CONFLICT');self.assertEqual(state(r,'DOOR_OBSTRUCTION')['status'],'CONFLICT')
    def test_safety_over_conflict(self):
        b=body(safety=A,door=P,level=P,obstruction=A);b['observations'].append(dict(b['observations'][-1],id='extra',value=P));self.assertEqual(reason(b)['next']['kind'],'SAFETY_REVIEW')
    def test_skip_irrelevant(self):self.assertEqual(reason(body(safety=A,door=A,stop=A,level=A,power=A,noise=A))['next']['kind'],'TECHNICAL_REVIEW')
    def test_unknown_not_repeated(self):self.assertEqual(reason(body(safety=A,door=P,stop=A,level=A,power=A,noise=A,obstruction=U,misalignment=U))['next']['kind'],'TECHNICAL_REVIEW')
    def test_comparison(self):
        c=compare();self.assertEqual(c['cases'],12);self.assertEqual(c['same_outcomes'],12);self.assertEqual(c['reserved_primary_runs_executed'],0)
    def test_publication_human_readable(self):
        t=publication_body()['text'];self.assertIn('Anomalie de porte avec obstacle rapporté',t);self.assertNotIn('"domains"',t)
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.ctx=demo();self.s,self.t=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None);self.app=create_pcm_app(self.s);self.c=TestClient(self.app);self.addCleanup(self.c.close);self.info=self.app.state.information;self.v=seed_publication(self.info,self.t);self.iid='DIFF-'+uuid.uuid4().hex;self.s.create(self.t['AGENT-A'],'CREATE-'+self.iid,{'incident_id':self.iid,'report':'EXERCICE FICTIF. Ascenseur indisponible.'});self.p=PathRunner(self.c,self.t['AGENT-A'],self.iid);self.path='/maintenance/incidents/'+self.iid
    def preview(self,b=None):return self.p.call(self.path+'/technical-review',b or body(safety=A,door=P,obstruction=P))
    def payload(self):
        b=body(safety=A,door=P,obstruction=P);r=self.preview(b);return dict(b,binding=r['binding'],expected_head=r['head'],reason='Formation')
    def save(self,b=None,status=201):return self.p.call(self.path+'/technical-memory',b or self.payload(),status)
    def view(self):return self.p.call(self.path+'/technical-memory?revision='+str(self.p.rev))
    def test_bound_preview(self):
        r=self.preview();self.assertEqual(r['binding']['publication_id'],DOC+'-v1');self.assertFalse(r['operational_authorization']);self.assertEqual(self.view()['records'],[])
    def test_save_and_isolation(self):
        before=self.p.read();r=self.save();self.assertEqual(r['assessment']['differentiation']['patterns'],self.view()['records'][0]['assessment']['differentiation']['patterns']);self.assertEqual(before,self.p.read());self.assertEqual(self.p.call('/workspace/incidents/'+self.iid+'/evidence')['evidence'],[])
    def test_stale_head(self):
        b=self.payload();self.save(b);self.save(b,409)
    def test_revision_invalidates(self):
        self.save();self.p.cmd('begin');self.assertFalse(self.view()['records'][0]['current'])
    def test_withdraw_invalidates(self):
        self.save();self.info.action(self.t['PUBLISHER-A'],self.v['version_id'],'withdraw',{'expected_revision':3,'reason':'Formation'});self.assertFalse(self.view()['records'][0]['current']);self.p.call(self.path+'/technical-review',body(safety=A),409)
    def test_readonly(self):
        p=PathRunner(self.c,self.t['LECTEUR-A'],self.iid);p.call(self.path+'/technical-memory',self.payload(),403)
    def test_catalog_isolation(self):self.assertEqual(self.p.call('/ai/retrieval?q='+DOC+'-v1')['hits'],[])
    def test_g2_nominal(self):
        self.save();self.p.qualify();self.p.obs('C1');self.p.check();self.p.guide();self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED')
    def test_static(self):
        h=self.c.get('/').text;self.assertIn('0.7.8',h);self.assertLess(h.index('id="lab-context"'),h.index('id="technical-context"'));self.assertIn('Profils de signalement',self.c.get('/pcm.js').text)
