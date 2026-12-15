"""Mandatory real PostgreSQL 16/pgvector checks; never silently substitute SQLite."""
import os,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from apps.api.pcm_5b2 import create_pcm_app
from packages.retrieval.postgres_rank import extension_info,postgres_rank
from tools.demo_g4b import demo
from tests.unit.test_pg_rank import Fixture
from packages.retrieval.service import snapshot

class LiveRankTests(unittest.TestCase):
    def setUp(self):
        dsn=os.environ['REKOA_TEST_POSTGRES_DSN'];cm=demo(dsn);self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None);self.e=Fixture();self.c=TestClient(create_pcm_app(self.s,self.e));self.addCleanup(self.c.close)
    def req(self,q,who='AGENT-A',**params):return self.c.get('/ai/retrieval',params={'q':q,**params},headers={'Authorization':'Bearer '+self.t[who]} if who else {})
    def search(self,q,**params):
        r=self.req(q,**params);self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_extension(self):self.assertTrue(extension_info(self.s.db)['pgvector_version'])
    def test_actual_vector_and_fts(self):
        r=self.search('no physical action');self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertEqual(r['hits'][0]['source_ref']['section'],'S3');self.assertIn('SEMANTIC',r['hits'][0]['retrieval_channels']);self.assertEqual(r['semantic_status'],'FIXTURE_ONLY')
        r=self.search('confirmation documentaire');self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertTrue(any('LEXICAL' in h['retrieval_channels'] and h['source_ref']['section']=='S2' for h in r['hits']))
    def test_exact_bypass(self):self.assertEqual(self.search('CHK-01')['ranking_backend'],'EXACT_REFERENCE_PYTHON');self.assertEqual(self.search('CHK-999')['hits'],[]);self.assertEqual(self.e.calls,0)
    def test_fts_fallback(self):
        with patch.object(self.e,'encode',side_effect=RuntimeError()):
            r=self.search('confirmation documentaire');self.assertEqual(r['ranking_backend'],'POSTGRES_FTS');self.assertEqual(r['retrieval_mode'],'LEXICAL_ONLY');self.assertTrue(r['hits'])
    def test_scope(self):
        self.t['AGENT-B']=self.s.provision('AGENT-B',['R-B'],['READ']);r=self.search('confirmation documentaire',who='AGENT-B');self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertFalse(any('CHK-01' in x for x in self.e.texts));self.assertFalse(any(h['source_ref']['version_id']=='DEMO-P01-v2' for h in r['hits']))
    def publish(self):
        for who,action,rev in [('AUTHOR-A','submit',0),('APPROVER-A','approve',1),('PUBLISHER-A','publish',2)]:self.s.knowledge.action(self.t[who],'DEMO-P01-v3',action,{'expected_revision':rev,'reason':'Test synthétique'})
    def test_replacement(self):
        self.search('confirmation documentaire');self.publish();r=self.search('confirmation documentaire');self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertFalse(any(h['source_ref']['version_id']=='DEMO-P01-v2' for h in r['hits']));self.assertFalse(any('CHK-01' in t for t in self.e.texts))
    def test_publication_during_encoding(self):self.e.callback=self.publish;self.assertEqual(self.req('no physical action').status_code,409)
    def test_revocation_during_encoding(self):self.e.callback=lambda:self.s.revoke('AGENT-A');self.assertEqual(self.req('no physical action').status_code,401)
    def test_context_mutation(self):
        t=self.t['AGENT-A'];self.s.create(t,'create-key',{'incident_id':'INC-T','report':'Fictif'});self.e.callback=lambda:self.s.command(t,'INC-T','begin','begin-key',{'expected_revision':0});self.assertEqual(self.req('no physical action',iid='INC-T',revision=0).status_code,409)
    def test_arabic_semantic(self):self.assertEqual(self.search('تدخل مادي')['ranking_backend'],'POSTGRES_FTS_PGVECTOR')
    def test_sql_metacharacters(self):
        r=self.search("confirmation '; DROP TABLE accounts; --");self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertEqual(self.search('CHK-01')['status'],'RESULTS')
    def test_temp_table_not_persistent(self):
        self.search('confirmation documentaire');c=self.s.db.connect()
        try:self.assertIsNone(c.execute("SELECT to_regclass('pg_temp.rekoa_rank')").fetchone()[0]);self.assertIsNone(c.execute("SELECT to_regclass('rekoa_rank')").fetchone()[0])
        finally:c.close()
    def test_no_write(self):
        t=self.t['AGENT-A'];self.s.create(t,'create-key',{'incident_id':'INC-T','report':'Fictif'});before=self.s.read(t,'INC-T');r=self.search('no physical action',iid='INC-T',revision=0);self.assertEqual(r['ranking_backend'],'POSTGRES_FTS_PGVECTOR');self.assertEqual(before,self.s.read(t,'INC-T'));self.assertTrue(r['not_authorization'])
