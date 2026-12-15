import json,unittest,math
from unittest.mock import patch
from types import SimpleNamespace
from packages.retrieval.postgres_rank import vector_literal,postgres_rank
from packages.retrieval.hybrid_pg import retrieve_pg
from packages.application.service import Rejection
from tools.demo_g4b import demo
from apps.api.pcm_5b2 import create_pcm_app
from fastapi.testclient import TestClient
from packages.retrieval.ranking import block_key

V=[1.]+[0.]*383
W=[0.,1.]+[0.]*382
class Fixture:
    kind='FIXTURE_ONLY'
    def __init__(self,callback=None):self.calls=0;self.callback=callback;self.texts=[]
    def encode(self,texts):
        self.calls+=1;self.texts=texts
        if self.callback:self.callback()
        return [V]+[V if 'Aucun geste physique' in t else W for t in texts[1:]]

class VectorTests(unittest.TestCase):
    def test_normalize(self):self.assertAlmostEqual(sum(x*x for x in json.loads(vector_literal([2.]*384))),1.)
    def test_dimension(self):
        with self.assertRaises(ValueError):vector_literal([1.,2.])
    def test_zero(self):
        with self.assertRaises(ValueError):vector_literal([0.]*384)
    def test_nan(self):
        with self.assertRaises(ValueError):vector_literal([float('nan')]+V[1:])
    def test_bool(self):
        with self.assertRaises(ValueError):vector_literal([True]+V[1:])
    def test_sqlite_not_sql(self):
        with self.assertRaises(ValueError):postgres_rank(SimpleNamespace(postgres=False),'test',[])

class ReferenceTests(unittest.TestCase):
    def setUp(self):
        cm=demo();self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None);self.e=Fixture();self.c=TestClient(create_pcm_app(self.s,self.e));self.addCleanup(self.c.close)
    def req(self,q,who='AGENT-A'):
        return self.c.get('/ai/retrieval',params={'q':q},headers={'Authorization':'Bearer '+self.t[who]} if who else {})
    def test_sqlite_identity(self):
        r=self.req('no physical action').json();self.assertEqual(r['ranking_backend'],'PYTHON_REFERENCE');self.assertEqual(r['semantic_status'],'FIXTURE_ONLY');self.assertEqual(r['hits'][0]['source_ref']['section'],'S3')
    def test_exact_no_model(self):
        self.assertEqual(self.req('CHK-01').json()['hits'][0]['source_ref']['section'],'S2');self.assertEqual(self.e.calls,0)
    def test_unknown_exact(self):self.assertEqual(self.req('CHK-999').json()['hits'],[]);self.assertEqual(self.e.calls,0)
    def test_auth(self):self.assertEqual(self.req('test',None).status_code,401);self.assertEqual(self.e.calls,0)
    def test_ui_assets(self):self.assertIn('PostgreSQL FTS + pgvector',self.c.get('/pcm.js').text)

class DispatchTests(unittest.TestCase):
    # Isolate orchestration only. Actual SQL is validated by test_pg_rank_live.
    def setUp(self):
        self.s=SimpleNamespace(db=SimpleNamespace(postgres=True));self.e=Fixture();self.blocks=[{'source_ref':{'version_id':'DEMO-P01-v2','section':'S3','document_id':'DEMO-P01'},'exact_excerpt':'Aucun geste physique.'}];self.meta={'corpus_version':'test'};self.snap=patch('packages.retrieval.hybrid_pg.snapshot',return_value=(self.meta,self.blocks,'same')).start();self.addCleanup(patch.stopall)
    def test_dispatch(self):
        with patch('packages.retrieval.hybrid_pg.postgres_rank',return_value=([],[(block_key(self.blocks[0]),.9,[])])) as sql:
            r=retrieve_pg(self.s,'x','no physical action',embedder=self.e);self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertEqual(r['semantic_status'],'FIXTURE_ONLY');self.assertTrue(r['hits'][0]['not_authorization']);self.assertEqual(sql.call_args.args[2],self.blocks)
    def test_sql_failure(self):
        with patch('packages.retrieval.hybrid_pg.postgres_rank',side_effect=RuntimeError('secret')):
            r=retrieve_pg(self.s,'x','geste',embedder=self.e);self.assertEqual(r['ranking_backend'],'PYTHON_FALLBACK');self.assertEqual(r['retrieval_mode'],'LEXICAL_ONLY');self.assertNotIn('secret',str(r))
    def test_model_failure_fts(self):
        with patch.object(self.e,'encode',side_effect=RuntimeError()),patch('packages.retrieval.hybrid_pg.postgres_rank',return_value=([],[])) as sql:
            r=retrieve_pg(self.s,'x','geste',embedder=self.e);self.assertEqual(r['ranking_backend'],'POSTGRES_FTS');self.assertIsNone(sql.call_args.args[3])
    def test_changed_binding(self):
        self.snap.side_effect=[(self.meta,self.blocks,'a'),(self.meta,self.blocks,'b')]
        with patch('packages.retrieval.hybrid_pg.postgres_rank',return_value=([],[])),self.assertRaises(Rejection):retrieve_pg(self.s,'x','geste',embedder=self.e)
    def test_arabic_semantic_dispatch(self):
        with patch('packages.retrieval.hybrid_pg.postgres_rank',return_value=([],[])) as sql:
            retrieve_pg(self.s,'x','تدخل مادي',embedder=self.e);self.assertTrue(sql.called)
