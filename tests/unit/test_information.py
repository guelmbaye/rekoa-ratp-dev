import os,unittest,concurrent.futures
from copy import deepcopy
from unittest.mock import patch
from hashlib import sha256
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5e3 import create_pcm_app
from packages.application.service import Rejection
from packages.contracts.validation import canonical_digest

BODY={'document_id':'INFO-SUIVI','version_number':1,'title':'Repères documentaires fictifs','allowed_roles':['R-A'],'text':'[S1]\nLa fiche de suivi fictive comporte un identifiant documentaire.\n\n[S2]\nLe registre fictif est un inventaire des documents.\n','synthetic_only':True}

class InformationTests(unittest.TestCase):
    def setUp(self):
        self.cm=demo(os.getenv('REKOA_TEST_POSTGRES_DSN'));self.s,self.t=self.cm.__enter__();self.addCleanup(self.cm.__exit__,None,None,None)
        self.app=create_pcm_app(self.s);self.c=TestClient(self.app);self.addCleanup(self.c.close);self.info=self.app.state.information
        self.t['OTHER']=self.s.provision('OTHER',['R-B'],['READ']);self.t['AUTHOR-B']=self.s.provision('AUTHOR-B',['R-B'],['READ','AUTHOR'])
    def call(self,path,body=None,who='AGENT-A',status=200):
        h={'Authorization':'Bearer '+self.t[who]} if who else {};r=self.c.get(path,headers=h) if body is None else self.c.post(path,json=body,headers=h);self.assertEqual(r.status_code,status,(path,r.text));return r.json()
    def create(self,body=None,status=201,who='AUTHOR-A'):return self.call('/information/import',deepcopy(BODY) if body is None else body,who,status)
    def action(self,action,rev,who,vid='INFO-SUIVI-v1',status=200):return self.call('/information/governance/'+vid+'/'+action,{'expected_revision':rev,'reason':'Revue synthétique'},who,status)
    def published(self):
        self.create();self.action('submit',0,'AUTHOR-A');self.action('approve',1,'APPROVER-A');return self.action('publish',2,'PUBLISHER-A')
    def search(self,q='fiche',who='AGENT-A'):return self.call('/information/search?q='+q,who=who)
    def test_import_requires_auth(self):self.create(status=401,who=None)
    def test_import_requires_author(self):self.create(status=403,who='AGENT-A')
    def test_cannot_upload_operational_fields(self):self.create({**BODY,'procedure_id':'DEMO-P01'},422)
    def test_requires_synthetic_only(self):self.create({**BODY,'synthetic_only':False},422)
    def test_namespace(self):self.create({**BODY,'document_id':'DEMO-P01'},422)
    def test_role_scope(self):self.create({**BODY,'allowed_roles':['R-B']},422)
    def test_no_traversal(self):self.create({**BODY,'document_id':'INFO-../X'},422)
    def test_duplicate_sections(self):self.create({**BODY,'text':'[S1]\na\n[S1]\nb'},422)
    def test_no_unreferenced_prefix(self):self.create({**BODY,'text':'hidden\n[S1]\na'},422)
    def test_empty_section(self):self.create({**BODY,'text':'[S1]\n\n'},422)
    def test_invalid_controls(self):self.create({**BODY,'text':'[S1]\na\u0000b'},422)
    def test_oversize(self):self.create({**BODY,'text':'[S1]\n'+'a'*12001},422)
    def test_draft_hidden(self):
        self.create();self.assertEqual(self.search()['hits'],[]);self.call('/information/documents/INFO-SUIVI-v1',status=404);self.call('/information/governance',status=403)
        self.assertEqual(len(self.call('/information/governance',who='AUTHOR-A')['versions']),1)
        self.assertEqual(self.call('/information/governance',who='AUTHOR-B')['versions'],[])
    def test_publish_requires_lifecycle(self):self.create();self.action('publish',0,'PUBLISHER-A',status=409)
    def test_no_self_approval_even_after_role_change(self):
        self.create();self.action('submit',0,'AUTHOR-A');self.t['AUTHOR-A']=self.s.provision('AUTHOR-A',['R-A'],['READ','APPROVE']);self.action('approve',1,'AUTHOR-A',status=409)
    def test_publisher_independent(self):
        self.create();self.action('submit',0,'AUTHOR-A');self.action('approve',1,'APPROVER-A');self.t['APPROVER-A']=self.s.provision('APPROVER-A',['R-A'],['READ','PUBLISH']);self.action('publish',2,'APPROVER-A',status=409)
    def test_stale_revision(self):self.create();self.action('submit',0,'AUTHOR-A');self.action('approve',0,'APPROVER-A',status=409)
    def test_duplicate_version(self):self.create();self.create(status=409)
    def test_only_next_version(self):self.create({**BODY,'version_number':2},409)
    def test_exact_quote_and_role(self):
        p=self.published();hit=self.search()['hits'][0];self.assertEqual(hit['exact_excerpt'],p['text'][hit['start_char']:hit['end_char']]);self.assertEqual(hit['excerpt_sha256'],sha256(hit['exact_excerpt'].encode()).hexdigest());self.assertTrue(hit['not_authorization']);self.assertEqual(self.search(who='OTHER')['hits'],[]);self.call('/information/documents/INFO-SUIVI-v1',who='OTHER',status=404)
    def test_unknown_reference_abstains(self):self.published();self.assertEqual(self.search('INFO-ABSENT')['hits'],[])
    def test_withdraw_hides(self):self.published();self.action('withdraw',3,'PUBLISHER-A');self.assertEqual(self.search()['hits'],[]);self.call('/information/documents/INFO-SUIVI-v1',status=404)
    def test_replacement_atomic(self):
        self.published();self.create({**BODY,'version_number':2,'text':'[S1]\nNouvelle fiche de classement fictive.'});self.action('submit',0,'AUTHOR-A',vid='INFO-SUIVI-v2');self.action('approve',1,'APPROVER-A',vid='INFO-SUIVI-v2');self.action('publish',2,'PUBLISHER-A',vid='INFO-SUIVI-v2');self.assertEqual({h['source_ref']['version_id'] for h in self.search()['hits']},{'INFO-SUIVI-v2'});self.assertEqual(self.search('INFO-SUIVI-v1')['hits'],[])
        self.assertEqual([s['status'] for s in self.call('/information/governance',who='AUTHOR-A')['versions']],['SUPERSEDED','PUBLISHED'])
    def test_concurrent_submit(self):
        self.create()
        def submit():
            try:self.info.action(self.t['AUTHOR-A'],'INFO-SUIVI-v1','submit',{'expected_revision':0,'reason':'Test'});return 200
            except Rejection as e:return e.status
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:self.assertEqual(sorted(ex.map(lambda _:submit(),range(2))),[200,409])
    def test_corrupt_snapshot_refused(self):
        self.published()
        with self.s.db.transaction() as c:self.info.q(c,'UPDATE information_versions SET digest=? WHERE version_id=?','0'*64,'INFO-SUIVI-v1')
        self.call('/information/search?q=fiche',status=503)
    def test_corrupt_history_refused(self):
        self.published()
        with self.s.db.transaction() as c:self.info.q(c,'UPDATE information_history SET event_digest=? WHERE version_id=? AND revision=?','0'*64,'INFO-SUIVI-v1',1)
        self.call('/information/search?q=fiche',status=503)
    def test_rollback_replacement(self):
        self.published();self.create({**BODY,'version_number':2});vid='INFO-SUIVI-v2';self.action('submit',0,'AUTHOR-A',vid=vid);self.action('approve',1,'APPROVER-A',vid=vid);old=self.info.save
        def fail(c,s,*args):
            if s['version_id']==vid:raise RuntimeError('injected')
            return old(c,s,*args)
        self.info.save=fail
        try:
            with self.assertRaises(RuntimeError):self.info.action(self.t['PUBLISHER-A'],vid,'publish',{'expected_revision':2,'reason':'Test rollback'})
        finally:self.info.save=old
        self.assertEqual({h['source_ref']['version_id'] for h in self.search()['hits']},{'INFO-SUIVI-v1'})
        self.assertEqual([s['status'] for s in self.call('/information/governance',who='AUTHOR-A')['versions']],['PUBLISHED','APPROVED'])
    def test_revocation(self):self.published();self.s.revoke('AGENT-A');self.call('/information/search?q=fiche',status=401)
    def test_persistence(self):self.published();self.assertEqual(create_pcm_app(self.s).state.information.search(self.t['AGENT-A'],'fiche')['status'],'RESULTS')
    def test_operational_corpus_unchanged(self):
        with self.s.db.transaction() as c:before=canonical_digest(self.s.knowledge.manifest(c))
        self.published()
        with self.s.db.transaction() as c:self.assertEqual(before,canonical_digest(self.s.knowledge.manifest(c)),"OPERATIONAL_MANIFEST_CHANGED")
        self.assertEqual(self.call('/ai/retrieval?q=INFO-SUIVI-v1')['hits'],[],"INFORMATION_REFERENCE_MATCHED_OPERATIONAL")
    def test_html_like_text_literal(self):
        self.create({**BODY,'text':'[S1]\n<script>alert(1)</script> texte de test'});self.action('submit',0,'AUTHOR-A');self.action('approve',1,'APPROVER-A');self.action('publish',2,'PUBLISHER-A');r=self.c.get('/information/documents/INFO-SUIVI-v1',headers={'Authorization':'Bearer '+self.t['AGENT-A']});self.assertTrue(r.headers['content-type'].startswith('application/json'));self.assertIn('<script>',r.json()['text'])
    def test_history_attributed_and_restricted(self):
        self.published();path='/information/governance/INFO-SUIVI-v1/history';r=self.call(path,who='APPROVER-A');self.assertEqual([x['action'] for x in r['events']],['IMPORT','SUBMIT','APPROVE','PUBLISH']);self.assertEqual([x['actor_id'] for x in r['events']],['AUTHOR-A','AUTHOR-A','APPROVER-A','PUBLISHER-A']);self.assertEqual(r['events'][3]['previous_digest'],r['events'][2]['event_digest']);self.call(path,status=403);self.call(path,who='AUTHOR-B',status=404)

    def test_information_reference_no_ranker(self):
        self.published()
        with patch('apps.api.pcm_5e3.retrieve_pg',side_effect=AssertionError('ranker must not run')) as rank:
            for q in ('INFO-SUIVI-v1','info-absent-v2','INFO-SUIVI','INFO-SUIVI-v1 CHK-01','fiche INFO-SUIVI-v2'):
                r=self.call('/ai/retrieval?q='+q);self.assertEqual(r['hits'],[]);self.assertEqual(r['ranking_backend'],'INFORMATION_NAMESPACE_EXCLUDED');self.assertTrue(r['not_authorization'])
            rank.assert_not_called()
    def test_information_reference_authentication(self):
        self.call('/ai/retrieval?q=INFO-SUIVI-v1',who=None,status=401)
        self.s.revoke('AGENT-A');self.call('/ai/retrieval?q=INFO-SUIVI-v1',status=401)
    def test_information_reference_context_validation(self):
        self.call('/ai/retrieval?q=INFO-SUIVI-v1&iid=INC-UNKNOWN',status=422)
        self.call('/ai/retrieval?q=INFO-SUIVI-v1&revision=0',status=422)
        self.call('/ai/retrieval?q=INFO-SUIVI-v1&iid=INC-UNKNOWN&revision=0',status=404)
    def test_information_reference_stale_snapshot(self):
        with patch('apps.api.pcm_5e3.snapshot',side_effect=[({},[],'a'),({},[],'b')]):self.call('/ai/retrieval?q=INFO-SUIVI-v1',status=409)
    def test_operational_reference_still_delegates(self):
        from apps.api.pcm_5e3 import retrieve_pg
        with patch('apps.api.pcm_5e3.retrieve_pg',wraps=retrieve_pg) as rank:
            r=self.call('/ai/retrieval?q=CHK-01');self.assertEqual(r['hits'][0]['source_ref']['section'],'S2');rank.assert_called_once()
        r=self.call('/ai/retrieval?q=symbolique');self.assertTrue(r['hits']);self.assertEqual(r['ranking_backend'],'POSTGRES_FTS' if self.s.db.postgres else 'PYTHON_REFERENCE')
    def test_information_reference_before_and_after_withdrawal(self):
        self.published();self.assertTrue(self.search('INFO-SUIVI-v1')['hits'])
        self.assertEqual(self.call('/ai/retrieval?q=INFO-SUIVI-v1')['hits'],[])
        self.action('withdraw',3,'PUBLISHER-A');self.assertEqual(self.search('INFO-SUIVI-v1')['hits'],[])
        self.assertEqual(self.call('/ai/retrieval?q=INFO-SUIVI-v1')['hits'],[])
