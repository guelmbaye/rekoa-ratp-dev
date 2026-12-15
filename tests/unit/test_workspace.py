import os,tempfile,unittest,uuid,json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from apps.api.workspace import create_workspace_app
from packages.adapters.store import Database
from packages.application.workspace import WorkspaceService
from packages.application.service import Rejection
from packages.contracts.validation import canonical_digest
from tests.unit import test_knowledge as fixture
ROOT=Path(__file__).resolve().parents[2];DSN=os.environ.get('REKOA_TEST_POSTGRES_DSN')
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        if DSN:
            import psycopg
            self.schema='rekoa_test_'+uuid.uuid4().hex
            with psycopg.connect(DSN,connect_timeout=5,autocommit=True) as c:c.execute('CREATE SCHEMA '+self.schema)
            def cleanup():
                with psycopg.connect(DSN,connect_timeout=5,autocommit=True) as c:c.execute('DROP SCHEMA '+self.schema+' CASCADE')
            self.addCleanup(cleanup);self.db=Database(DSN,postgres=True,schema=self.schema)
        else:self.db=Database(Path(self.temp.name)/'test.db')
        self.at=datetime(2026,12,4,10,tzinfo=timezone.utc);self.service=WorkspaceService(self.db,ROOT,lambda:self.at.isoformat());self.service.migrate();self.service.migrate();self.token=self.service.provision('AGENT-A',['R-A'],['READ','CHECK','GUIDE']);self.other=self.service.provision('AGENT-B',['R-B'],['READ','CHECK','GUIDE']);self.client=TestClient(create_workspace_app(self.service),raise_server_exceptions=False);self.addCleanup(self.client.close);self.publisher=self.service.provision('PUBLISHER-A',['R-A'],['READ','PUBLISH'])
    headers=fixture.KnowledgeTests.headers;create=fixture.KnowledgeTests.create;command=fixture.KnowledgeTests.command;evaluate=fixture.KnowledgeTests.evaluate;read=fixture.KnowledgeTests.read;ok=fixture.KnowledgeTests.ok;setup_inc=fixture.KnowledgeTests.setup_inc;obs=fixture.KnowledgeTests.obs;nominal=fixture.KnowledgeTests.nominal;change=fixture.KnowledgeTests.change
    def get(self,s='',token=None):return self.client.get('/workspace/incidents/INC-1'+s,headers=self.headers(token))
    def post(self,s,body,token=None,key=None):return self.client.post('/workspace/incidents/INC-1/'+s,headers=self.headers(token,key),json=body)
    def prepared(self):
        rev=self.setup_inc();d=self.ok(self.evaluate(rev));self.assertEqual(d['issue'],'ESCALATE');self.ok(self.command('escalations',rev,decision_id=d['decision_id']));return rev+1
    def preview(self,rev,role='R-A',token=None):return self.post('transfer-preview',{'expected_revision':rev,'target_role':role},token)
    def transfer_body(self,rev):
        p=self.ok(self.preview(rev));return {'expected_revision':rev,'target_role':'R-A','dossier_digest':p['dossier_digest'],'attested':True}
    def grant(self,permission='SUMMARY',recipient='AGENT-B',active=True):self.service.grant('INC-1',recipient,permission,active)
    def export(self,rev,token=None):return self.post('export',{'expected_revision':rev},token)
    def audit_count(self):
        with self.db.transaction() as c:return self.service.q(c,'SELECT COUNT(*) FROM workspace_audit').fetchone()[0]
    def test_health(self):self.ok(self.client.get('/health/ready'))
    def test_unauthenticated(self):self.assertEqual(self.client.get('/workspace/incidents').status_code,401)
    def test_default_deny(self):self.ok(self.create(),201);self.assertEqual(self.get(token=self.other).status_code,404)
    def test_summary_projection(self):
        self.setup_inc();self.grant();s=self.ok(self.get(token=self.other));self.assertEqual(s['access'],'SHARED_SUMMARY');self.assertNotIn('report',s);self.assertNotIn('context',s)
    def test_shared_no_detail(self):self.setup_inc();self.grant();self.assertEqual(self.get('/evidence',self.other).status_code,404);self.assertEqual(self.read(self.other).status_code,404)
    def test_shared_no_mutation(self):self.setup_inc();self.grant();self.assertEqual(self.command('context',2,token=self.other,asset_id='DEMO-B',mode='NORMAL',scope='B').status_code,404)
    def test_shared_list(self):
        self.setup_inc();self.grant();r=self.ok(self.client.get('/workspace/incidents',headers=self.headers(self.other)));self.assertEqual([s['incident_id'] for s in r['incidents']],['INC-1'])
    def test_shared_revoke(self):self.setup_inc();self.grant();self.grant(active=False);self.assertEqual(self.get(token=self.other).status_code,404)
    def test_grant_revision_bound(self):
        self.setup_inc();self.grant();t=self.service.provision('AGENT-B',['R-B'],['READ']);self.assertEqual(self.get(token=t).status_code,404)
    def test_evidence_projection(self):
        self.obs(self.setup_inc(),'C1','1');r=self.ok(self.get('/evidence'));self.assertEqual(len(r['evidence']),2);self.assertTrue(r['evidence'][1]['human_confirmation']);self.assertNotIn('actor_id',r['evidence'][1]);self.assertTrue(r['historical_only'])
    def test_context_evidence_historical(self):
        rev=self.obs(self.setup_inc(),'C1','1');self.ok(self.command('context',rev,asset_id='DEMO-B',mode='NORMAL',scope='B'));self.assertTrue(all(not e['context_current'] for e in self.ok(self.get('/evidence'))['evidence']))
    def test_retired_source_redacted(self):
        rev=self.obs(self.setup_inc(),'C1','1');d=self.ok(self.evaluate(rev));self.ok(self.command('checks/CHK-01/confirm',rev,decision_id=d['decision_id'],code='C2',value=True,evidence_id='CHECK-E',event_id='CHECK-C'));self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2'));p=self.ok(self.get('/evidence'));self.assertEqual(p['redacted_evidence_count'],1);self.assertNotIn('DEMO-P01-v2',json.dumps(p))
    def test_export_default_deny(self):self.setup_inc();self.assertEqual(self.export(2).status_code,403)
    def test_export_shared_denied(self):self.setup_inc();self.grant();self.assertEqual(self.export(2,self.other).status_code,404)
    def test_export_grant_owner_only(self):
        self.setup_inc()
        with self.assertRaises(Rejection):self.grant('EXPORT')
    def test_export_valid_hash_and_audit(self):
        rev=self.obs(self.setup_inc(),'C1','1');self.grant('EXPORT','AGENT-A');r=self.ok(self.export(rev));self.assertEqual(r['sha256'],canonical_digest(r['data']));self.assertTrue(r['data']['not_an_authorization']);self.assertEqual(self.audit_count(),2);self.assertNotIn('Fictif DEMO',json.dumps(r))
    def test_export_stale(self):self.setup_inc();self.grant('EXPORT','AGENT-A');self.assertEqual(self.export(1).json()['code'],'STALE_REVISION');self.assertEqual(self.audit_count(),1)
    def test_export_revocation(self):self.setup_inc();self.grant('EXPORT','AGENT-A');self.grant('EXPORT','AGENT-A',False);self.assertEqual(self.export(2).status_code,403)
    def test_export_rollback(self):
        self.setup_inc();self.grant('EXPORT','AGENT-A');original=self.service.audit
        def fail(c,e):original(c,e);raise RuntimeError('injected')
        self.service.audit=fail
        try:self.assertEqual(self.export(2).status_code,503)
        finally:self.service.audit=original
        self.assertEqual(self.audit_count(),1)
    def test_audit_corruption(self):
        self.setup_inc();self.grant('EXPORT','AGENT-A')
        with self.db.transaction() as c:self.service.q(c,'UPDATE workspace_audit SET digest=? WHERE sequence=1','bad')
        self.assertEqual(self.export(2).status_code,503);self.assertEqual(self.client.get('/health/ready').status_code,503)
    def test_directory_scoped(self):
        r=self.ok(self.client.get('/workspace/directory',headers=self.headers()));self.assertEqual([c['role'] for c in r['contacts']],['R-A']);self.assertFalse(r['contacts'][0]['reachable'])
    def test_prepared_not_transmitted(self):
        rev=self.prepared();p=self.ok(self.preview(rev));self.assertFalse(p['dossier']['transmitted']);self.assertEqual(p['dossier_digest'],canonical_digest(p['dossier']));self.assertEqual(self.ok(self.read())['state'],'QUALIFYING')
    def test_no_preparation(self):rev=self.setup_inc();self.assertEqual(self.preview(rev).json()['code'],'NO_CURRENT_PREPARATION')
    def test_target_scope(self):rev=self.prepared();self.assertEqual(self.preview(rev,'R-B').status_code,403)
    def test_transfer_attestation(self):
        rev=self.prepared();body=self.transfer_body(rev);r=self.ok(self.post('transfer',body));self.assertEqual(r['state'],'ESCALATED');self.assertFalse(r['delivery_verified']);self.assertEqual(r['transfer_status'],'DEMO_MANUAL_ATTESTATION');self.assertEqual(self.audit_count(),1)
    def test_transfer_no_attestation(self):rev=self.prepared();body=self.transfer_body(rev);body['attested']=False;self.assertEqual(self.post('transfer',body).status_code,422)
    def test_transfer_hash_mismatch(self):rev=self.prepared();body=self.transfer_body(rev);body['dossier_digest']='bad';self.assertEqual(self.post('transfer',body).json()['code'],'DOSSIER_DIGEST_MISMATCH')
    def test_transfer_stale_context(self):rev=self.prepared();body=self.transfer_body(rev);self.ok(self.command('context',rev,asset_id='DEMO-B',mode='NORMAL',scope='B'));self.assertEqual(self.post('transfer',body).json()['code'],'STALE_REVISION')
    def test_transfer_expiry(self):rev=self.prepared();body=self.transfer_body(rev);self.at+=timedelta(minutes=6);self.assertEqual(self.post('transfer',body).json()['code'],'STALE_PREPARATION')
    def test_transfer_publication(self):rev=self.prepared();body=self.transfer_body(rev);self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2'));self.assertEqual(self.post('transfer',body).json()['code'],'STALE_PREPARATION')
    def test_transfer_idempotency(self):
        rev=self.prepared();body=self.transfer_body(rev);key=uuid.uuid4().hex;self.ok(self.post('transfer',body,key=key));r=self.ok(self.post('transfer',body,key=key));self.assertTrue(r['replayed']);self.assertEqual(self.audit_count(),1)
    def test_transfer_concurrent(self):
        rev=self.prepared();body=self.transfer_body(rev)
        with ThreadPoolExecutor(max_workers=2) as ex:rs=list(ex.map(lambda _:self.post('transfer',body),range(2)))
        self.assertEqual(sorted(r.status_code for r in rs),[200,409]);self.assertEqual(self.audit_count(),1)
    def test_transfer_rollback(self):
        rev=self.prepared();body=self.transfer_body(rev);original=self.service.audit
        def fail(c,e):original(c,e);raise RuntimeError('injected')
        self.service.audit=fail
        try:self.assertEqual(self.post('transfer',body).status_code,503)
        finally:self.service.audit=original
        self.assertEqual(self.ok(self.read())['state'],'QUALIFYING');self.assertEqual(self.audit_count(),0)
if __name__=='__main__':unittest.main()
