import json, os, tempfile, unittest, uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from apps.api.main import create_app
from packages.adapters.store import Database
from packages.application.service import Service
ROOT=Path(__file__).resolve().parents[2]
DSN=os.environ.get('REKOA_TEST_POSTGRES_DSN')
class TransactionTests(unittest.TestCase):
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
        self.db.migrate(); self.db.migrate(); self.at=datetime(2026,12,4,10,tzinfo=timezone.utc); self.service=Service(self.db,ROOT,lambda:self.at.isoformat()); self.token=self.service.provision('AGENT-A',['R-A'],['READ','CHECK','GUIDE']); self.client=TestClient(create_app(self.service),raise_server_exceptions=False); self.addCleanup(self.client.close)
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
    def test_health(self): self.assertEqual(self.ok(self.client.get('/health/ready'))['backend'],'postgres' if DSN else 'sqlite-test')
    def test_unauthenticated(self): self.assertEqual(self.client.get('/incidents/INC-1').status_code,401)
    def test_invalid_token(self): self.assertEqual(self.read('forged').status_code,401)
    def test_no_cleartext_token(self):
        with self.db.transaction() as c:
            row=self.service.q(c,'SELECT token_hash FROM sessions').fetchone(); self.assertNotEqual(row[0],self.token); self.assertEqual(len(row[0]),64)
    def test_create_and_read(self): self.ok(self.create(),201); self.assertEqual(self.ok(self.read())['state'],'OPEN'); self.assertEqual(self.counts()[:3],(1,1,1))
    def test_object_isolation(self):
        self.ok(self.create(),201); b=self.service.provision('AGENT-B',['R-B'],['READ','CHECK','GUIDE']); self.assertEqual(self.read(b).status_code,404); self.assertEqual(self.command('begin',0,token=b).status_code,404)
    def test_read_only(self):
        self.ok(self.create(),201); t=self.service.provision('AGENT-A',['R-A'],['READ']); self.ok(self.read(t)); self.assertEqual(self.command('begin',0,token=t).status_code,403)
    def test_revocation(self): self.ok(self.create(),201); self.service.revoke('AGENT-A'); self.assertEqual(self.read().status_code,401)
    def test_expiry(self): self.at+=timedelta(hours=9); self.assertEqual(self.create().status_code,401)
    def test_no_actor_spoof(self):
        r=self.client.post('/incidents',headers=self.headers(),json={'incident_id':'INC-1','report':'DEMO','actor_id':'B'}); self.assertEqual(r.status_code,422); self.assertEqual(self.counts(),(0,0,0,0,0))
    def test_no_direct_snapshot(self):
        rev=self.setup_inc(); r=self.client.post('/incidents/INC-1/evaluate',headers=self.headers(),json={'expected_revision':rev,'confirmed_observations':[]}); self.assertEqual(r.status_code,422)
    def test_idempotent_create(self):
        a=self.ok(self.create('K'),201); b=self.ok(self.create('K'),201); self.assertFalse(a['replayed']); self.assertTrue(b['replayed']); self.assertEqual(self.counts()[:3],(1,1,1))
    def test_idempotency_conflict(self): self.ok(self.create('K'),201); self.assertEqual(self.create('K',iid='OTHER').json()['code'],'IDEMPOTENCY_CONFLICT')
    def test_command_idempotency(self):
        self.ok(self.create(),201); a=self.ok(self.command('begin',0,key='C')); b=self.ok(self.command('begin',0,key='C')); self.assertEqual(a['revision'],b['revision']); self.assertTrue(b['replayed']); self.assertEqual(self.counts()[:3],(1,2,2))
    def test_stale_revision(self): self.setup_inc(); self.assertEqual(self.command('context',1,asset_id='DEMO-B',mode='NORMAL',scope='B').json()['code'],'STALE_REVISION')
    def test_concurrency(self):
        self.ok(self.create(),201)
        with ThreadPoolExecutor(max_workers=2) as ex: rs=list(ex.map(lambda _:self.command('begin',0),range(2)))
        self.assertEqual(sorted(r.status_code for r in rs),[200,409]); self.assertEqual(self.counts()[:3],(1,2,2))
    def test_concurrent_same_key(self):
        self.ok(self.create(),201)
        with ThreadPoolExecutor(max_workers=2) as ex: rs=list(ex.map(lambda _:self.command('begin',0,key='K'),range(2)))
        self.assertEqual([r.status_code for r in rs],[200,200]); self.assertEqual(sorted(r.json()['replayed'] for r in rs),[False,True]); self.assertEqual(self.counts()[:3],(1,2,2))
    def test_rollback(self):
        self.ok(self.create(),201); before=self.counts(); original=self.service.record_receipt
        def fail(*args): raise RuntimeError('fault injection after persistence')
        self.service.record_receipt=fail
        try: self.assertEqual(self.command('begin',0).status_code,503)
        finally: self.service.record_receipt=original
        self.assertEqual(self.counts(),before); self.assertEqual(self.ok(self.read())['revision'],0); self.ok(self.command('begin',0))
    def test_restart(self):
        rev,d=self.nominal(); fresh=Service(self.db,ROOT,lambda:self.at.isoformat()); other=TestClient(create_app(fresh),raise_server_exceptions=False)
        with other: r=other.post('/incidents/INC-1/accept',headers=self.headers(),json={'expected_revision':rev,'decision_id':d}); self.ok(r)
        self.assertEqual(self.ok(self.read())['state'],'PROCEDURE_APPLICABLE')
    def test_separate_guide_grant(self):
        rev,d=self.nominal(); t=self.service.provision('AGENT-A',['R-A'],['READ','CHECK']); self.assertEqual(self.command('accept',rev,token=t,decision_id=d).status_code,403); self.assertEqual(self.ok(self.evaluate(rev,t))['reason_codes'],['GUIDE_GRANT_REQUIRED'])
    def test_entitlement_revision(self):
        rev,d=self.nominal(); t=self.service.provision('AGENT-A',['R-A'],['READ','CHECK','GUIDE']); self.assertEqual(self.read().status_code,401); self.assertEqual(self.command('accept',rev,token=t,decision_id=d).json()['code'],'STALE_DECISION')
    def test_expired_decision(self):
        rev,d=self.nominal(); self.at+=timedelta(minutes=6); self.assertEqual(self.command('accept',rev,decision_id=d).json()['code'],'STALE_DECISION')
    def test_aba(self):
        rev,d=self.nominal(); self.ok(self.command('context',rev,asset_id='DEMO-B',scope='B',mode='NORMAL')); self.ok(self.command('context',rev+1,asset_id='DEMO-A',scope='A',mode='NORMAL')); self.assertEqual(self.command('accept',rev+2,decision_id=d).json()['code'],'STALE_DECISION'); self.assertNotEqual(self.ok(self.evaluate(rev+2))['issue'],'APPLICABLE')
    def test_check_binding(self):
        rev=self.obs(self.setup_inc(),'C1','1'); d=self.ok(self.evaluate(rev)); self.assertEqual(d['next_check_id'],'CHK-01'); args=dict(decision_id=d['decision_id'],code='C2',value=True,evidence_id='CHECK-E',event_id='CHECK-C'); self.assertEqual(self.command('checks/CHK-02/confirm',rev,**args).status_code,409); self.ok(self.command('checks/CHK-01/confirm',rev,**args)); self.assertEqual(self.ok(self.evaluate(rev+1))['issue'],'APPLICABLE')
    def test_verified_outcome(self):
        rev,d=self.nominal(); self.ok(self.command('accept',rev,decision_id=d)); self.ok(self.command('guidance-start',rev+1,decision_id=d)); self.ok(self.command('steps/DEMO-STEP-01/confirm',rev+2,decision_id=d)); self.ok(self.command('verification-request',rev+3,decision_id=d)); before=self.counts(); self.assertEqual(self.command('outcomes',rev+4,decision_id=d).json()['code'],'OUTCOME_NOT_VERIFIED'); self.assertEqual(self.counts(),before); self.ok(self.command('outcome-confirm',rev+4,decision_id=d,code='V1',value=True,evidence_id='OUT-E',event_id='OUT-C')); self.assertEqual(self.ok(self.command('outcomes',rev+5,decision_id=d))['state'],'RESOLVED_VERIFIED')
    def test_audit_corruption(self):
        self.ok(self.create(),201)
        with self.db.transaction() as c: self.service.q(c,'UPDATE audit_events SET digest=?','tampered')
        self.assertEqual(self.read().json()['code'],'STORAGE_INTEGRITY')
    def test_decision_corruption(self):
        rev,d=self.nominal()
        with self.db.transaction() as c: self.service.q(c,'UPDATE decisions SET digest=?','tampered')
        self.assertEqual(self.command('accept',rev,decision_id=d).json()['code'],'STORAGE_INTEGRITY')
    def test_no_generic_transition(self): self.setup_inc(); self.assertEqual(self.command('transition',2,target='RESOLVED_VERIFIED').status_code,404)
    def test_bad_value_type(self): self.setup_inc(); self.assertEqual(self.command('evidence',2,evidence_id='BAD',code='C1',value=1).status_code,422)
if __name__=='__main__': unittest.main()
