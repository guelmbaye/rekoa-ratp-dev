import os,unittest,uuid,threading
from unittest.mock import patch
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5c2 import create_pcm_app
from tests.unit.test_extraction import Fixture
from packages.application.service import token_digest

class ReviewTests(unittest.TestCase):
    def setUp(self):
        cm=demo(os.getenv('REKOA_TEST_POSTGRES_DSN'));self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None);self.tok=self.t['AGENT-A'];self.iid='INC-REVIEW';self.llm=Fixture();self.app=create_pcm_app(self.s,llm=self.llm);self.c=TestClient(self.app);self.addCleanup(self.c.close);self.seed(self.iid)
    def seed(self,iid,report='C1 est vrai. C2 est faux.'):
        self.s.create(self.tok,'create-'+iid,{'incident_id':iid,'report':report});self.s.command(self.tok,iid,'begin','begin-'+iid,{'expected_revision':0});self.s.command(self.tok,iid,'context','context-'+iid,{'expected_revision':1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'})
    def post(self,action,body,who='AGENT-A',iid=None,key=None):
        h={'Idempotency-Key':key or uuid.uuid4().hex};
        if who:h['Authorization']='Bearer '+self.t[who]
        return self.c.post('/ai/incidents/'+(iid or self.iid)+'/'+action,json=body,headers=h)
    def preview(self):
        r=self.post('review-preview',{'expected_revision':2});self.assertEqual(r.status_code,200,r.text);return r.json()
    def body(self,d=None,choices=None):
        d=d or self.preview();return {'expected_revision':2,'review_ticket':d['review_ticket'],'choices':choices if choices is not None else [{'index':0,'action':'CONFIRM','reason':'Observation revue'},{'index':1,'action':'REJECT','reason':'Non établi'}]}
    def commit(self,body,**kwargs):return self.post('review',body,**kwargs)
    def snap(self):
        with self.s.db.transaction() as c:
            b=self.s.bound(c);a,_=b.actor(c,self.tok,'CHECK');i=b.load(c,self.iid,a);return i.snapshot(),i.truth('C1')['truth_state'],i.truth('C2')['truth_state']
    def test_preview_read_only(self):
        before=self.snap();p=self.preview();self.assertTrue(p['review_ticket']);self.assertFalse(p['persisted']);self.assertEqual(self.snap(),before)
    def test_confirm_and_reject(self):
        r=self.commit(self.body());self.assertEqual(r.status_code,200,r.text);s,x,y=self.snap();self.assertEqual((x,y),('TRUE','UNKNOWN'));self.assertEqual(s['revision'],8);self.assertEqual(len(s['confirmations']),1);self.assertEqual(self.s.evaluate(self.tok,self.iid,{'expected_revision':8})['issue'],'NEED_EVIDENCE');self.assertTrue(any(e['assertion_type']=='EXTRACTED' and e['status']=='REJECTED' for e in s['evidence']))
    def test_correction_human_lineage(self):
        b=self.body();b['choices'][1].update(action='CORRECT',value=True);r=self.commit(b);self.assertEqual(r.status_code,200,r.text);s,x,y=self.snap();self.assertEqual((x,y),('TRUE','TRUE'));self.assertEqual(self.s.evaluate(self.tok,self.iid,{'expected_revision':s['revision']})['issue'],'APPLICABLE');e=next(e for e in s['evidence'] if e['evidence_id']==r.json()['reviewed'][1]['confirmed_id']);parent=s['provenance'][e['evidence_id']]['parent_id'];self.assertEqual(next(v for v in s['evidence'] if v['evidence_id']==parent)['assertion_type'],'REPORTED')
    def test_audit_provenance(self):
        r=self.commit(self.body());self.assertEqual(r.status_code,200,r.text)
        import json
        with self.s.db.transaction() as c:
            raw,digest=self.s.q(c,'SELECT event_json,digest FROM workspace_audit ORDER BY sequence DESC LIMIT 1').fetchone();e=json.loads(raw);self.assertEqual(e['action'],'AI_HUMAN_REVIEW');self.assertEqual(e['proposals'][0]['quote'],'C1 est vrai.');self.assertEqual(e['model_status'],'FIXTURE_ONLY');self.assertEqual(digest,r.json()['audit_digest']);self.assertEqual(e['actor_id'],'AGENT-A')
    def test_anon(self):self.assertEqual(self.post('review-preview',{'expected_revision':2},who=None).status_code,401);self.assertEqual(self.llm.calls,0)
    def test_reader(self):self.assertEqual(self.post('review-preview',{'expected_revision':2},who='LECTEUR-A').status_code,403);self.assertEqual(self.llm.calls,0)
    def test_reader_commit(self):self.assertEqual(self.commit(self.body(),who='LECTEUR-A').status_code,403)
    def test_other_owner(self):self.t['OTHER']=self.s.provision('OTHER',['R-A'],['READ','CHECK']);self.assertEqual(self.commit(self.body(),who='OTHER').status_code,404)
    def test_forged_ticket(self):b=self.body();b['review_ticket']='fake';self.assertEqual(self.commit(b).status_code,409);self.assertEqual(self.snap()[0]['revision'],2)
    def test_payload_injection(self):b=self.body();b['choices'][0]['code']='V1';self.assertEqual(self.commit(b).status_code,422)
    def test_partial(self):b=self.body();b['choices'].pop();self.assertEqual(self.commit(b).status_code,422)
    def test_duplicate(self):b=self.body();b['choices'][1]['index']=0;self.assertEqual(self.commit(b).status_code,422)
    def test_missing_reason(self):b=self.body();b['choices'][0]['reason']='';self.assertEqual(self.commit(b).status_code,422)
    def test_wrong_value_type(self):b=self.body();b['choices'][0].update(action='CORRECT',value=1);self.assertEqual(self.commit(b).status_code,422)
    def test_noop_correction(self):b=self.body();b['choices'][0].update(action='CORRECT',value=True);self.assertEqual(self.commit(b).status_code,422)
    def test_confirm_override(self):b=self.body();b['choices'][0]['value']=False;self.assertEqual(self.commit(b).status_code,422)
    def test_expiry(self):self.app.state.review.ttl=-1;b=self.body();self.assertEqual(self.commit(b).status_code,409)
    def test_context_change(self):b=self.body();self.s.command(self.tok,self.iid,'context','change',{'expected_revision':2,'asset_id':'DEMO-B','mode':'NORMAL','scope':'B'});self.assertEqual(self.commit(b).status_code,409)
    def test_publication(self):
        b=self.body()
        for who,action,rev in [('AUTHOR-A','submit',0),('APPROVER-A','approve',1),('PUBLISHER-A','publish',2)]:self.s.knowledge.action(self.t[who],'DEMO-P01-v3',action,{'expected_revision':rev,'reason':'Synthetic'})
        self.assertEqual(self.commit(b).status_code,409)
    def test_revocation(self):b=self.body();self.s.revoke('AGENT-A');self.assertEqual(self.commit(b).status_code,401)
    def test_cross_incident(self):b=self.body();self.seed('OTHER-I');self.assertEqual(self.commit(b,iid='OTHER-I').status_code,409)
    def test_replay(self):b=self.body();r=self.commit(b,key='ONE');self.assertEqual(r.status_code,200,r.text);rr=self.commit(b,key='ONE');self.assertEqual(rr.status_code,200,rr.text);self.assertTrue(rr.json()['replayed']);self.assertEqual(self.commit(b,key='TWO').status_code,409);self.assertEqual(self.snap()[0]['revision'],8)
    def test_rollback(self):
        b=self.body();before=self.snap()
        with patch.object(self.s,'audit',side_effect=RuntimeError('injected')):
            with TestClient(self.app,raise_server_exceptions=False) as c:
                r=c.post('/ai/incidents/'+self.iid+'/review',json=b,headers={'Authorization':'Bearer '+self.tok,'Idempotency-Key':'FAIL'});self.assertEqual(r.status_code,503)
        self.assertEqual(self.snap(),before);self.assertEqual(self.commit(b).status_code,200)
    def test_concurrent(self):
        b=self.body();from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as ex:codes=list(ex.map(lambda k:self.commit(b,key=k).status_code,['ONE','TWO']))
        self.assertEqual(sorted(codes),[200,409]);self.assertEqual(self.snap()[0]['revision'],8)
    def test_no_candidate(self):self.seed('NO-I','Aucun code.');r=self.post('review-preview',{'expected_revision':2},iid='NO-I');self.assertEqual(r.status_code,200);self.assertIsNone(r.json()['review_ticket'])
    def test_model_unavailable(self):
        with patch.object(self.llm,'infer',side_effect=RuntimeError('failure')):d=self.preview()
        self.assertIsNone(d['review_ticket']);self.assertEqual(self.snap()[0]['revision'],2)
    def test_conflict_not_authorized(self):
        self.seed('CONFLICT-I','C1 est vrai. C1 est faux.');d=self.post('review-preview',{'expected_revision':2},iid='CONFLICT-I').json();b=self.body(d,[{'index':0,'action':'CONFIRM','reason':'Revu'},{'index':1,'action':'CONFIRM','reason':'Revu'}]);r=self.commit(b,iid='CONFLICT-I');self.assertEqual(r.status_code,200,r.text);self.assertNotEqual(self.s.evaluate(self.tok,'CONFLICT-I',{'expected_revision':r.json()['revision']})['issue'],'APPLICABLE')
    def test_history_owner_only(self):
        r=self.commit(self.body());self.assertEqual(r.status_code,200,r.text);path='/ai/incidents/'+self.iid+'/reviews';get=lambda who:self.c.get(path,headers={'Authorization':'Bearer '+self.t[who]});d=get('AGENT-A');self.assertEqual(d.status_code,200,d.text);self.assertTrue(d.json()['historical_only']);self.assertEqual(d.json()['reviews'][0]['proposals'][0]['quote'],'C1 est vrai.');self.s.grant(self.iid,'LECTEUR-A','SUMMARY');self.assertEqual(get('LECTEUR-A').status_code,404)
