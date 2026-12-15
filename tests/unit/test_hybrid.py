import os,unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5b1 import create_pcm_app
from packages.retrieval.local_embedding import inventory,verify_lock,FILES
from packages.retrieval.hybrid import retrieve_hybrid
from packages.application.service import Rejection

class Fixture:
    kind='FIXTURE_ONLY'
    def __init__(self,callback=None): self.calls=0;self.callback=callback;self.texts=[]
    def encode(self,texts):
        self.calls+=1;self.texts=texts
        if self.callback:self.callback()
        return [[1.,0.]]+[[1.,0.] if 'Aucun geste physique' in t else [0.,1.] for t in texts[1:]]

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.cm=demo(os.getenv('REKOA_TEST_POSTGRES_DSN'));self.s,self.t=self.cm.__enter__();self.addCleanup(self.cm.__exit__,None,None,None);self.e=Fixture();self.c=TestClient(create_pcm_app(self.s,self.e));self.addCleanup(self.c.close)
    def req(self,q,who='AGENT-A',**params):return self.c.get('/ai/retrieval',params={'q':q,**params},headers={'Authorization':'Bearer '+self.t[who]} if who else {})
    def search(self,q,**params):
        r=self.req(q,**params);self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_semantic_only_fixture(self):
        r=self.search('physical intervention forbidden');self.assertEqual(r['semantic_status'],'FIXTURE_ONLY');self.assertEqual(r['retrieval_mode'],'HYBRID_RRF');self.assertEqual(r['hits'][0]['source_ref']['section'],'S3');self.assertEqual(r['hits'][0]['retrieval_channels'],['SEMANTIC']);self.assertIsNone(r['model'])
    def test_arabic_query(self):self.assertEqual(self.search('تدخل مادي')['semantic_status'],'FIXTURE_ONLY')
    def test_exact_code_skips_model(self):
        r=self.search('CHK-01');self.assertEqual(r['semantic_status'],'EXACT_REFERENCE_LEXICAL');self.assertEqual(r['hits'][0]['source_ref']['section'],'S2');self.assertEqual(self.e.calls,0)
    def test_unknown_code_no_semantic_override(self):
        self.assertEqual(self.search('CHK-999 procédure')['hits'],[]);self.assertEqual(self.e.calls,0)
    def test_draft_never_encoded(self):
        self.search('physical intervention forbidden');self.assertFalse(any('CHK-03' in t for t in self.e.texts));self.assertFalse(any('CHK-02' in t for t in self.e.texts))
    def test_role_scope(self):
        self.t['AGENT-B']=self.s.provision('AGENT-B',['R-B'],['READ']);self.search('physical intervention forbidden',who='AGENT-B');self.assertFalse(any('CHK-01' in t for t in self.e.texts))
    def test_no_write(self):
        tok=self.t['AGENT-A'];self.s.create(tok,'create-key',{'incident_id':'INC-T','report':'Fictif'});before=self.s.read(tok,'INC-T');r=self.search('physical intervention forbidden',iid='INC-T',revision=0);self.assertEqual(before,self.s.read(tok,'INC-T'));self.assertTrue(r['not_authorization']);self.assertNotIn('decision_id',r)
    def test_fallback(self):
        with patch.object(self.e,'encode',side_effect=RuntimeError('private error')):
            r=self.search('confirmation documentaire');self.assertEqual(r['semantic_status'],'UNAVAILABLE_LEXICAL_FALLBACK');self.assertEqual(r['retrieval_mode'],'LEXICAL_ONLY');self.assertTrue(r['hits']);self.assertNotIn('private error',str(r))
    def test_bad_vector_count_fallback(self):
        with patch.object(self.e,'encode',return_value=[[1,0]]):self.assertEqual(self.search('confirmation documentaire')['semantic_status'],'UNAVAILABLE_LEXICAL_FALLBACK')
    def test_invalid_vector_fallback(self):
        with patch.object(self.e,'encode',side_effect=lambda texts:[[float('nan'),0]]*len(texts)):self.assertEqual(self.search('confirmation documentaire')['semantic_status'],'UNAVAILABLE_LEXICAL_FALLBACK')
    def test_model_kind_cannot_fake_real(self):
        self.e.kind='UNRECOGNIZED';r=self.search('physical intervention forbidden');self.assertEqual(r['semantic_status'],'UNAVAILABLE_LEXICAL_FALLBACK');self.assertEqual(r['hits'],[])
    def test_anonymous_never_encodes(self):self.assertEqual(self.req('confirmation documentaire',who=None).status_code,401);self.assertEqual(self.e.calls,0)
    def test_publication_during_encoding_rejected(self):
        def publish():
            for who,action,rev in [('AUTHOR-A','submit',0),('APPROVER-A','approve',1),('PUBLISHER-A','publish',2)]:self.s.knowledge.action(self.t[who],'DEMO-P01-v3',action,{'expected_revision':rev,'reason':'Test synthétique'})
        self.e.callback=publish;self.assertEqual(self.req('physical intervention forbidden').status_code,409)
    def test_revocation_during_encoding_rejected(self):
        self.e.callback=lambda:self.s.revoke('AGENT-A');self.assertEqual(self.req('physical intervention forbidden').status_code,401)
    def test_context_mutation_during_encoding_rejected(self):
        token=self.t['AGENT-A'];self.s.create(token,'create-key',{'incident_id':'INC-T','report':'Fictif'});self.e.callback=lambda:self.s.command(token,'INC-T','begin','begin-key',{'expected_revision':0});self.assertEqual(self.req('physical intervention forbidden',iid='INC-T',revision=0).status_code,409)
    def test_citations_verifiable(self):
        r=self.search('physical intervention forbidden');h=r['hits'][0];raw=self.s.documents(self.t['AGENT-A'],version_id=h['source_ref']['version_id'])['text'];self.assertEqual(raw[h['start_char']:h['end_char']],h['exact_excerpt'])
    def test_disabled_model(self):
        r=retrieve_hybrid(self.s,self.t['AGENT-A'],'confirmation documentaire');self.assertEqual(r['semantic_status'],'NOT_CONFIGURED');self.assertTrue(r['hits'])
    def test_exact_after_publication(self):
        for who,action,rev in [('AUTHOR-A','submit',0),('APPROVER-A','approve',1),('PUBLISHER-A','publish',2)]:self.s.knowledge.action(self.t[who],'DEMO-P01-v3',action,{'expected_revision':rev,'reason':'Test synthétique'})
        self.assertEqual(self.search('CHK-01')['hits'],[]);self.assertEqual(self.search('CHK-03')['hits'][0]['source_ref']['version_id'],'DEMO-P01-v3');self.assertEqual(self.e.calls,0)

class ModelLockTests(unittest.TestCase):
    def test_missing_files(self):
        with tempfile.TemporaryDirectory() as t,self.assertRaises(ValueError):inventory(t)
    def test_weight_hash(self):
        with tempfile.TemporaryDirectory() as t:
            for n in FILES:(Path(t)/n).write_text('{}')
            with self.assertRaisesRegex(ValueError,'MODEL_WEIGHT_HASH_MISMATCH'):inventory(t)
    def test_lock_missing(self):
        with tempfile.TemporaryDirectory() as t,self.assertRaises(FileNotFoundError):verify_lock(t)
