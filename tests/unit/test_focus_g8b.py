import json,unittest,uuid,os
from unittest.mock import patch
from fastapi.testclient import TestClient
from apps.api.pcm_8b import create_pcm_app,ROOT,STATIC
from apps.api.pcm_8a2 import create_pcm_app as prior
from tools.demo_g4b import demo
from tools.release_g8b import seed_unified,preflight
from tools.maintenance_g6b2b import PathRunner
from tests.unit.test_extraction import Fixture
from tests.unit.test_hybrid import Fixture as Embedding
from tools.adaptive_g6b2c import History
from tools.verify_package import verify

class Focus(unittest.TestCase):
    def setUp(self):
        cm=demo(os.getenv('REKOA_TEST_POSTGRES_DSN'));self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None)
        self.llm=Fixture();self.emb=Embedding();self.app=create_pcm_app(self.s,History(),self.emb,self.llm);self.token=seed_unified(self.s,self.app,self.t);self.c=TestClient(self.app);self.addCleanup(self.c.close);self.p=PathRunner(self.c,self.token,'LAB-AI-01');self.path='/ai/incidents/LAB-AI-01'
    def preview(self):return self.p.call(self.path+'/review-preview',{'expected_revision':self.p.rev})
    def commit(self,d,status=200):
        r=self.p.call(self.path+'/review',{'expected_revision':d['revision'],'review_ticket':d['review_ticket'],'choices':[{'index':0,'action':'CONFIRM','reason':'Référence revue humainement'},{'index':1,'action':'REJECT','reason':'Disponibilité à établir'}]},status)
        if status==200:self.p.rev=r['revision']
        return r
    def test_manifest(self):
        self.assertEqual(verify(ROOT,ROOT/'manifest.json')['status'],'PASS_PACKAGE');old=json.loads((ROOT/'evidence/upstream/gate8a2_manifest.json').read_text());new={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text())['files']};self.assertEqual(len(old['files']),431);self.assertTrue(all(new.get(x['path'])==x for x in old['files']))
    def test_routes(self):
        a=prior(self.s).openapi();b=self.app.openapi();self.assertEqual(a['paths'],b['paths']);self.assertEqual(a['components'],b['components'])
    def test_assets(self):
        for url in ('/','/pcm.js','/pcm.css','/brand/logo-dark.svg','/brand/icon-light.svg'):
            r=self.c.get(url);self.assertEqual(r.status_code,200);self.assertIn("connect-src 'self'",r.headers['content-security-policy']);self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertIn('data-ai="fixture"',self.c.get('/').text);self.assertIn('v0.8.5',self.c.get('/').text)
    def test_no_auth_before_models(self):
        self.assertEqual(self.c.post(self.path+'/review-preview',json={'expected_revision':0}).status_code,401);self.assertEqual(self.c.get('/ai/retrieval?q=physical').status_code,401);self.assertEqual((self.llm.calls,self.emb.calls),(0,0))
    def test_same_dossier_end_to_end(self):
        self.p.qualify();before=self.p.read();d=self.preview();self.assertEqual(d['model_status'],'FIXTURE_ONLY');self.assertEqual([x['code'] for x in d['proposals']],['C1','C2']);self.assertEqual(self.p.read(),before);self.assertEqual(self.p.evaluate('ESCALATE')['issue'],'ESCALATE');self.assertEqual(self.p.call('/workspace/incidents/LAB-AI-01/evidence')['evidence'],[])
        self.commit(d);self.assertEqual(self.p.call(self.path+'/reviews')['revision'],self.p.rev);self.p.check();self.p.guide();self.assertEqual(self.p.cmd('outcomes',409,decision_id=self.p.decision)['code'],'OUTCOME_NOT_VERIFIED');self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED');self.assertEqual(len(self.p.call('/workspace/incidents')['incidents']),5)
    def test_stale_ticket_aba(self):
        self.p.qualify();d=self.preview();self.p.ctx('DEMO-B','B');self.p.ctx();self.assertEqual(self.commit(d,409)['code'],'STALE_REVIEW');self.assertEqual(self.p.evaluate('ESCALATE')['issue'],'ESCALATE')
    def test_incomplete_review(self):
        self.p.qualify();d=self.preview();r=self.p.call(self.path+'/review',{'expected_revision':self.p.rev,'review_ticket':d['review_ticket'],'choices':[{'index':0,'action':'CONFIRM','reason':'Revue'}]},422);self.assertEqual(r['code'],'REVIEW_ALL_CANDIDATES');self.assertEqual(self.p.read()['revision'],self.p.rev)
    def test_model_failure_manual_fallback(self):
        self.p.qualify();before=self.p.read();
        with patch.object(self.llm,'infer',side_effect=RuntimeError('fixture crash')):d=self.preview()
        self.assertEqual(d['model_status'],'FAILED');self.assertIsNone(d['review_ticket']);self.assertEqual(self.p.read(),before);self.p.obs('C1');self.p.check();self.p.guide();self.p.outcome();self.assertEqual(self.p.read()['state'],'RESOLVED_VERIFIED')
    def test_hybrid_and_info_boundary(self):
        r=self.p.call('/ai/retrieval?q=physical%20intervention%20forbidden');self.assertEqual(r['semantic_status'],'FIXTURE_ONLY');self.assertEqual(r['hits'][0]['source_ref']['section'],'S3');calls=self.emb.calls
        self.assertEqual(self.p.call('/ai/retrieval?q=INFO-REPERE-PCM-v1')['hits'],[]);self.assertEqual(self.emb.calls,calls);self.assertTrue(self.p.call('/information/search?q=INFO-REPERE-PCM-v1')['hits']);self.assertTrue(self.p.call('/maintenance/incidents/LAB-AI-01/history?revision=0')['not_authorization'])
    def test_technical_memory_and_ai_share_revision(self):
        self.p.qualify();path='/maintenance/incidents/LAB-AI-01';old=self.p.call(path+'/technical-memory?revision='+str(self.p.rev));self.assertTrue(old['binding']);d=self.preview();self.commit(d);self.p.call(path+'/technical-memory?revision='+str(self.p.rev));self.p.call(path+'/technical-memory?revision=2',status=409)
    def test_manual_mode(self):
        app=create_pcm_app(self.s);self.assertIn('data-ai="off"',TestClient(app).get('/').text);self.p.qualify()
        with TestClient(app) as c:
            p=PathRunner(c,self.token,'LAB-AI-01');p.rev=self.p.rev;d=p.call(self.path+'/review-preview',{'expected_revision':p.rev});self.assertEqual(d['reason'],'MODEL_NOT_CONFIGURED');self.assertIsNone(d['review_ticket']);self.assertTrue(p.call('/ai/retrieval?q=CHK-01')['hits']);p.obs('C1');p.check();p.guide();p.outcome()
    def test_paired_config(self):
        with self.assertRaisesRegex(ValueError,'BOTH_MODELS_OR_NEITHER'):create_pcm_app(self.s,llm=self.llm)
        with self.assertRaisesRegex(ValueError,'BOTH_MODELS_OR_NEITHER'):preflight(model_dir='missing')
    def test_ui_contract(self):
        html=(STATIC/'index.html').read_text(encoding='utf-8');js=(STATIC/'pcm.js').read_text(encoding='utf-8');self.assertIn('id="focus-inline"',html);self.assertIn('id="focus-work-view"',html);self.assertIn('id="focus-queue"',html);self.assertIn('focusAiReview',js);self.assertIn('focusMoveSupplement',js);self.assertIn('focus-source-excerpt',js);self.assertIn('data-full-document',js);self.assertIn('Autres observations de même valeur',js);self.assertIn('Ajouter une autre observation de résultat',js);self.assertIn('qualification-complete',js)
