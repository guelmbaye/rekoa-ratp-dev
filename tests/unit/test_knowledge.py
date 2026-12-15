import json, os, tempfile, unittest, uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from apps.api.governed import create_governed_app
from packages.adapters.store import Database
from packages.application.knowledge import GovernedService, CANDIDATE
from packages.contracts.validation import ContractError
ROOT=Path(__file__).resolve().parents[2]
DSN=os.environ.get('REKOA_TEST_POSTGRES_DSN')
class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        if DSN:
            import psycopg
            self.schema='rekoa_test_'+uuid.uuid4().hex
            with psycopg.connect(DSN,connect_timeout=5,autocommit=True) as c: c.execute('CREATE SCHEMA '+self.schema)
            def cleanup():
                with psycopg.connect(DSN,connect_timeout=5,autocommit=True) as c: c.execute('DROP SCHEMA '+self.schema+' CASCADE')
            self.addCleanup(cleanup); self.db=Database(DSN,postgres=True,schema=self.schema)
        else: self.db=Database(Path(self.temp.name)/'test.db')
        self.db.migrate(); self.db.migrate(); self.at=datetime(2026,12,4,10,tzinfo=timezone.utc); self.service=GovernedService(self.db,ROOT,lambda:self.at.isoformat()); self.service.knowledge.migrate(); self.service.knowledge.migrate(); self.token=self.service.provision('AGENT-A',['R-A'],['READ','CHECK','GUIDE']); self.client=TestClient(create_governed_app(self.service),raise_server_exceptions=False); self.addCleanup(self.client.close); self.author=self.service.provision('AUTHOR-A',['R-A'],['READ','AUTHOR']); self.approver=self.service.provision('APPROVER-A',['R-A'],['READ','APPROVE']); self.publisher=self.service.provision('PUBLISHER-A',['R-A'],['READ','PUBLISH'])
    def headers(self,token=None,key=None): return {'Authorization':'Bearer '+(self.token if token is None else token),'Idempotency-Key':key or uuid.uuid4().hex}
    def create(self,key=None,token=None,iid='INC-1'): return self.client.post('/incidents',headers=self.headers(token,key),json={'incident_id':iid,'report':'Fictif DEMO'})
    def command(self,action,rev,token=None,key=None,**args): return self.client.post('/incidents/INC-1/'+action,headers=self.headers(token,key),json={'expected_revision':rev,**args})
    def evaluate(self,rev,token=None): return self.client.post('/incidents/INC-1/evaluate',headers=self.headers(token),json={'expected_revision':rev})
    def read(self,token=None): return self.client.get('/incidents/INC-1',headers=self.headers(token))
    def ok(self,r,status=200): self.assertEqual(r.status_code,status,r.text); return r.json()
    def setup_inc(self):
        self.ok(self.create(),201); self.ok(self.command('begin',0)); self.ok(self.command('context',1,asset_id='DEMO-A',mode='NORMAL',scope='A')); return 2
    def obs(self,rev,code,tag,value=True):
        self.ok(self.command('evidence',rev,evidence_id='P'+tag,code=code,value=value)); self.ok(self.command('confirmations',rev+1,proposal_id='P'+tag,evidence_id='E'+tag,event_id='C'+tag,reason='Fictif')); return rev+2
    def nominal(self):
        rev=self.setup_inc(); rev=self.obs(rev,'C1','1'); rev=self.obs(rev,'C2','2'); d=self.ok(self.evaluate(rev)); self.assertEqual(d['issue'],'APPLICABLE'); return rev,d['decision_id']
    def counts(self):
        with self.db.transaction() as c: return tuple(self.service.q(c,'SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('incidents','incident_revisions','audit_events','decisions','idempotency_keys'))
    def change(self,action,rev,token,vid=CANDIDATE,**extra):
        return self.client.post(f'/knowledge/{vid}/{action}',headers=self.headers(token),json={'expected_revision':rev,'reason':'Revue DEMO',**extra})
    def publish(self):
        self.ok(self.change('submit',0,self.author)); self.ok(self.change('approve',1,self.approver)); self.ok(self.change('publish',2,self.publisher))
    def docs(self,token=None,vid=None,q=''):
        return self.client.get('/documents'+('/'+vid if vid else ''),params={'q':q},headers=self.headers(token))
    def review(self,token,vid=None): return self.client.get('/knowledge'+('/'+vid if vid else ''),headers=self.headers(token))
    def test_initial_manifest(self):
        v=self.ok(self.review(self.author)); self.assertEqual(v['revision'],0); self.assertEqual({x['version_id']:x['lifecycle']['status'] for x in v['versions']},{'DEMO-P01-v1':'WITHDRAWN','DEMO-P01-v2':'PUBLISHED',CANDIDATE:'DRAFT'})
    def test_health(self): self.assertEqual(self.ok(self.client.get('/health/ready'))['status'],'READY')
    def test_review_not_agent(self): self.assertEqual(self.review(self.token).status_code,403)
    def test_review_candidate_content(self):
        v=self.ok(self.review(self.approver,CANDIDATE))['versions'][0]; self.assertIn('CHK-03',v['text']); self.assertEqual(v['sha256'],v['procedure']['content_digest']); self.assertEqual(v['checks'][0]['check_id'],'CHK-03')
    def test_agent_read_scope(self):
        self.assertEqual({d['version_id'] for d in self.ok(self.docs())['documents']},{'DEMO-P01-v2','DEMO-M01-v1'}); self.assertEqual(self.docs(vid='DEMO-P02-v1').status_code,404)
    def test_read_only_can_consult(self):
        t=self.service.provision('READ-A',['R-A'],['READ']); self.ok(self.docs(t,'DEMO-P01-v2')); self.assertEqual(self.create(token=t).status_code,403)
    def test_draft_hidden(self): self.assertEqual(self.docs(vid=CANDIDATE).status_code,404); self.assertEqual(self.docs(vid='DEMO-P01-v1').status_code,404)
    def test_approved_hidden(self):
        self.ok(self.change('submit',0,self.author)); self.ok(self.change('approve',1,self.approver)); self.assertEqual(self.docs(vid=CANDIDATE).status_code,404)
    def test_search_scoped(self):
        self.assertEqual([d['version_id'] for d in self.ok(self.docs(q='CHK-01'))['documents']],['DEMO-P01-v2']); self.assertEqual(self.ok(self.docs(q='CHK-02'))['documents'],[])
    def test_unauthenticated(self): self.assertEqual(self.client.get('/documents').status_code,401)
    def test_agent_cannot_publish(self): self.assertEqual(self.change('publish',0,self.token).status_code,403)
    def test_wrong_role_governance(self):
        t=self.service.provision('AUTHOR-B',['R-B'],['READ','AUTHOR']); self.assertEqual(self.change('submit',0,t).status_code,404); self.assertEqual(self.review(t,CANDIDATE).status_code,404)
    def test_duties_provision(self):
        with self.assertRaises(ContractError): self.service.provision('X',['R-A'],['READ','AUTHOR','APPROVE'])
        with self.assertRaises(ContractError): self.service.provision('X',['R-A'],['READ','AUTHOR','CHECK'])
    def test_author_cannot_approve_after_reprovision(self):
        self.ok(self.change('submit',0,self.author)); t=self.service.provision('AUTHOR-A',['R-A'],['READ','APPROVE']); self.assertEqual(self.change('approve',1,t).status_code,409)
    def test_approver_cannot_publish_after_reprovision(self):
        self.ok(self.change('submit',0,self.author)); self.ok(self.change('approve',1,self.approver)); t=self.service.provision('APPROVER-A',['R-A'],['READ','PUBLISH']); self.assertEqual(self.change('publish',2,t).status_code,409)
    def test_unapproved_cannot_publish(self): self.assertEqual(self.change('publish',0,self.publisher).status_code,409)
    def test_revision_conflict(self):
        self.ok(self.change('submit',0,self.author)); self.assertEqual(self.change('approve',0,self.approver).json()['code'],'STALE_KNOWLEDGE_REVISION')
    def test_no_caller_policy(self): self.assertEqual(self.change('submit',0,self.author,status='PUBLISHED').status_code,422)
    def test_concurrent_publish(self):
        self.ok(self.change('submit',0,self.author)); self.ok(self.change('approve',1,self.approver))
        with ThreadPoolExecutor(max_workers=2) as ex: results=list(ex.map(lambda _:self.change('publish',2,self.publisher),range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[200,409]); self.assertEqual(self.ok(self.review(self.publisher))['revision'],3)
    def test_publish_atomically_supersedes(self):
        self.publish(); self.ok(self.docs(vid=CANDIDATE)); self.assertEqual(self.docs(vid='DEMO-P01-v2').status_code,404); self.assertEqual(self.ok(self.review(self.publisher,'DEMO-P01-v2'))['versions'][0]['lifecycle']['status'],'SUPERSEDED')
    def test_publication_invalidates_old_decision(self):
        rev,d=self.nominal(); self.publish(); self.assertEqual(self.command('accept',rev,decision_id=d).json()['code'],'STALE_DECISION'); new=self.ok(self.evaluate(rev)); self.assertEqual(new['applicable_procedure_version'],CANDIDATE); self.assertNotEqual(new['decision_id'],d)
    def test_withdraw_invalidates(self):
        rev,d=self.nominal(); self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2')); self.assertEqual(self.docs(vid='DEMO-P01-v2').status_code,404); self.assertEqual(self.command('accept',rev,decision_id=d).json()['code'],'STALE_DECISION'); self.assertEqual(self.ok(self.evaluate(rev))['issue'],'ESCALATE')
    def test_withdraw_active_guidance(self):
        rev,d=self.nominal(); self.ok(self.command('accept',rev,decision_id=d)); self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2')); self.assertEqual(self.command('guidance-start',rev+1,decision_id=d).json()['code'],'STALE_DECISION'); self.ok(self.command('reset-guidance',rev+1,reason='Version retirée'))
    def test_new_version_full_path(self):
        self.publish(); rev=self.obs(self.setup_inc(),'C1','1'); d=self.ok(self.evaluate(rev)); self.assertEqual(d['next_check_id'],'CHK-03'); self.ok(self.command('checks/CHK-03/confirm',rev,decision_id=d['decision_id'],code='C2',value=True,evidence_id='CHECK-E',event_id='CHECK-C')); rev+=1; d=self.ok(self.evaluate(rev)); self.assertEqual(d['applicable_procedure_version'],CANDIDATE); did=d['decision_id']; self.ok(self.command('accept',rev,decision_id=did)); self.ok(self.command('guidance-start',rev+1,decision_id=did)); self.assertEqual(self.command('verification-request',rev+2,decision_id=did).status_code,422); self.assertEqual(self.command('steps/DEMO-STEP-01/confirm',rev+2,decision_id=did).status_code,422); self.ok(self.command('steps/DEMO-STEP-03/confirm',rev+2,decision_id=did)); self.ok(self.command('verification-request',rev+3,decision_id=did)); self.assertEqual(self.command('outcomes',rev+4,decision_id=did).json()['code'],'OUTCOME_NOT_VERIFIED'); self.ok(self.command('outcome-confirm',rev+4,decision_id=did,code='V1',value=True,evidence_id='OUT-E',event_id='OUT-C')); self.assertEqual(self.ok(self.command('outcomes',rev+5,decision_id=did))['state'],'RESOLVED_VERIFIED')
    def test_retired_check_evidence_not_reused(self):
        rev=self.obs(self.setup_inc(),'C1','1'); d=self.ok(self.evaluate(rev)); self.ok(self.command('checks/CHK-01/confirm',rev,decision_id=d['decision_id'],code='C2',value=True,evidence_id='CHECK-E',event_id='CHECK-C')); rev+=1; self.assertEqual(self.ok(self.evaluate(rev))['issue'],'APPLICABLE'); self.publish(); new=self.ok(self.evaluate(rev)); self.assertEqual(new['next_check_id'],'CHK-03'); self.assertEqual(new['issue'],'NEED_EVIDENCE')
    def test_restart_active_version(self):
        self.publish(); other=GovernedService(self.db,ROOT,lambda:self.at.isoformat()); self.assertEqual(other.documents(self.token,version_id=CANDIDATE)['version_id'],CANDIDATE)
    def test_history_corruption_fails_closed(self):
        self.publish(); self.service.knowledge.migrate()
        with self.db.transaction() as c: self.db.sql(c,'UPDATE knowledge_history SET event_digest=? WHERE revision=1',('bad',))
        self.assertEqual(self.docs().status_code,503); self.assertEqual(self.create().status_code,503)
    def test_publication_rollback(self):
        self.ok(self.change('submit',0,self.author)); self.ok(self.change('approve',1,self.approver)); original=self.service.knowledge.manifest
        def fail(c): raise RuntimeError('injected after persist')
        self.service.knowledge.manifest=fail
        try: self.assertEqual(self.change('publish',2,self.publisher).status_code,503)
        finally: self.service.knowledge.manifest=original
        self.assertEqual(self.ok(self.review(self.publisher))['revision'],2); self.assertEqual(self.docs(vid=CANDIDATE).status_code,404); self.ok(self.docs(vid='DEMO-P01-v2'))
    def test_withdrawn_not_republished(self):
        self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2')); self.assertEqual(self.change('publish',1,self.publisher,'DEMO-P01-v2').status_code,409)
    def test_revoked_publisher(self): self.service.revoke('PUBLISHER-A'); self.assertEqual(self.change('withdraw',0,self.publisher,'DEMO-P01-v2').status_code,401)
    def test_stale_guidance_read_marker(self):
        rev,d=self.nominal(); self.ok(self.command('accept',rev,decision_id=d)); self.assertEqual(self.ok(self.read())['guidance_status'],'CURRENT'); self.ok(self.change('withdraw',0,self.publisher,'DEMO-P01-v2')); v=self.ok(self.read()); self.assertEqual(v['state'],'PROCEDURE_APPLICABLE'); self.assertEqual(v['guidance_status'],'STALE_OR_NOT_AUTHORIZED')
    def test_candidate_source_corruption(self):
        import shutil
        isolated=Path(self.temp.name)/'isolated'; shutil.copytree(ROOT/'corpus',isolated/'corpus'); shutil.copytree(ROOT/'migrations',isolated/'migrations'); other=GovernedService(self.db,isolated,lambda:self.at.isoformat()); p=isolated/'corpus/demo/sources/DEMO-P01-v3.txt'; p.write_bytes(p.read_bytes()+b'changed');
        with TestClient(create_governed_app(other),raise_server_exceptions=False) as client:
            self.assertEqual(client.get('/documents',headers=self.headers()).status_code,503)
            self.assertEqual(client.get('/health/ready').status_code,503)
if __name__=='__main__': unittest.main()
