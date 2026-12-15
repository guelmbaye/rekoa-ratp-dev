import json,unittest
from fastapi.testclient import TestClient
from apps.api.pcm_8c import create_pcm_app,ROOT,STATIC
from apps.api.pcm_8b import create_pcm_app as prior
from tools.demo_g4b import demo
from tools.release_g8c import seed_unified
from tools.maintenance_g6b2b import PathRunner
from tools.adaptive_g6b2c import History
from tools.verify_package import verify

class Integrated(unittest.TestCase):
    def setUp(self):
        cm=demo();self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None)
        self.app=create_pcm_app(self.s,History());token=seed_unified(self.s,self.app,self.t);self.c=TestClient(self.app);self.addCleanup(self.c.close);self.p=PathRunner(self.c,token,'LAB-01');self.path='/maintenance/incidents/LAB-01'
    def payload(self,values=()):
        return {'revision':self.p.rev,'family':'ELEVATOR','observations':[{'id':'O'+str(i),'question':k,'value':v,'origin':'DOCUMENT_REPORT','reference':'Compte rendu fictif de test'} for i,(k,v) in enumerate(values)]}
    def test_manifest(self):
        self.assertEqual(verify(ROOT,ROOT/'manifest.json')['status'],'PASS_PACKAGE');old=json.loads((ROOT/'evidence/upstream/gate8b_manifest.json').read_text());new={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text())['files']};self.assertEqual(len(old['files']),441);self.assertTrue(all(new.get(x['path'])==x for x in old['files']))
    def test_api_equivalence(self):
        a=prior(self.s).openapi();b=self.app.openapi();self.assertEqual(a['paths'],b['paths']);self.assertEqual(a['components'],b['components'])
    def test_technical_does_not_authorize(self):
        self.p.qualify();before=self.p.read();b=self.payload([('safety','ABSENT_REPORTED'),('door','PRESENT'),('obstruction','PRESENT')]);r=self.p.call(self.path+'/technical-review',b);self.assertFalse(r['operational_authorization']);self.assertFalse(r['cause_confirmed']);self.p.call(self.path+'/technical-memory',{**b,'binding':r['binding'],'expected_head':r['head'],'reason':'Synthèse de formation'},201);self.assertEqual(before,self.p.read());self.assertEqual(self.p.call('/workspace/incidents/LAB-01/evidence')['evidence'],[]);self.p.evaluate('ESCALATE')
    def test_safety_unknown(self):
        self.p.qualify();r=self.p.call(self.path+'/technical-review',self.payload([('safety','UNKNOWN')]));self.assertEqual(r['next']['kind'],'SAFETY_REVIEW');self.assertFalse(r['operational_authorization'])
    def test_invalidation(self):
        self.p.qualify();b=self.payload([('safety','ABSENT_REPORTED')]);r=self.p.call(self.path+'/technical-review',b);self.p.call(self.path+'/technical-memory',{**b,'binding':r['binding'],'expected_head':r['head'],'reason':'Formation'},201);self.p.ctx('DEMO-B','B');self.assertFalse(self.p.call(self.path+'/technical-memory?revision='+str(self.p.rev))['records'][0]['current']);self.p.call(self.path+'/technical-review',b,409)
    def test_static_contract(self):
        h=self.c.get('/').text;j=self.c.get('/pcm.js').text;self.assertIn('v0.8.6',h);self.assertIn('id="focus-technical-inline"',h);self.assertIn('current===\'LAB-01\'',j);self.assertIn('!summary.escalationPrepared',j);self.assertIn('row.dataset.evidenceGroup',j);self.assertIn("val.hidden=val.disabled",j);self.assertIn('Revenir à la qualification et à la décision',j)
