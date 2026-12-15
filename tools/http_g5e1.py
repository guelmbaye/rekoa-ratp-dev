"""Loopback HTTP review scenario; fixture and real modes are labelled separately."""
import socket,threading,time,uuid
import httpx,uvicorn
from tools.demo_g4b import demo
from apps.api.pcm_5e1 import create_pcm_app
from tests.unit.test_extraction import Fixture
from packages.extraction.local_llm import LocalLLM
from tests.unit.test_natural_review import REPORT

def run(dsn=None,llm=None):
    real=type(llm) is LocalLLM
    llm=llm if real else Fixture(('TRUE','FALSE'));checks=[]
    with demo(dsn) as (s,t):
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];server=uvicorn.Server(uvicorn.Config(create_pcm_app(s,llm=llm),log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            assert server.started
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=llm.timeout+30 if real else 15) as c:
                def call(path,body=None,who='AGENT-A',status=200,key=None):
                    h={'Idempotency-Key':key or uuid.uuid4().hex}
                    if who:h['Authorization']='Bearer '+t[who]
                    r=c.get(path,headers=h) if body is None else c.post(path,json=body,headers=h)
                    assert r.status_code==status,(path,r.status_code,r.text);return r.json()
                for p in ('/','/pcm.js','/pcm.css'):
                    r=c.get(p);assert r.status_code==200 and 'default-src' in r.headers['content-security-policy'] and r.headers['cache-control']=='no-store'
                checks.append('static_assets_security_headers')
                iid='INC-REVIEW';p='/incidents/'+iid;ai='/ai'+p
                call('/incidents',{'incident_id':iid,'report':REPORT},status=201);call(p+'/begin',{'expected_revision':0});call(p+'/context',{'expected_revision':1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'})
                call(ai+'/review-preview',{'expected_revision':2},who=None,status=401);call(ai+'/review-preview',{'expected_revision':2},who='LECTEUR-A',status=403);checks.append('auth_before_model')
                before=call(p);d=call(ai+'/review-preview',{'expected_revision':2});assert d['model_status']==('REAL_LOCAL_LLM' if real else 'FIXTURE_ONLY'),d;assert [(x['code'],x['value']) for x in d['proposals']]==[('C1',True),('C2',False)];assert all(REPORT[x['start']:x['end']]==x['quote'] for x in d['proposals']);assert d['review_ticket'] and before==call(p) and not d['persisted'];checks.append('exact_preview_no_write')
                assert call(p+'/evaluate',{'expected_revision':2})['issue']=='ESCALATE';checks.append('no_authority_before_review')
                b={'expected_revision':2,'review_ticket':d['review_ticket'],'choices':[{'index':0,'action':'CONFIRM','reason':'Revue explicite'},{'index':1,'action':'REJECT','reason':'Non établi'}]}
                call(ai+'/review',{**b,'choices':b['choices'][:1]},status=422);assert call(p)==before;checks.append('explicit_complete_review')
                r=call(ai+'/review',b,key='REVIEW-1');rev=r['revision'];assert rev==8 and len(r['reviewed'])==2 and r['not_authorization'];assert call(ai+'/review',b,key='REVIEW-1')['replayed'];call(ai+'/review',b,status=409);checks.append('atomic_review_and_replay')
                e=call('/workspace'+p+'/evidence');assert len([x for x in e['evidence'] if x['assertion_type']=='CONFIRMED'])==1;assert len([x for x in e['evidence'] if x['assertion_type']=='EXTRACTED' and x['status']=='REJECTED'])==1
                assert {v['evidence_id'] for v in e['evidence'] if v['provenance_only']}=={v['parent_id'] for v in r['reviewed']}
                call(p+'/confirmations',{'expected_revision':rev,'proposal_id':r['reviewed'][1]['parent_id'],'evidence_id':'E-FORBID','event_id':'C-FORBID','reason':'attempt'},status=422)
                checks.append('review_anchor_cannot_confirm')
                new=call(p+'/evaluate',{'expected_revision':rev});assert new['issue']=='NEED_EVIDENCE' and new['next_check_id']=='CHK-01';checks.append('confirmed_only_drives_g2')
                call(p+'/context',{'expected_revision':rev,'asset_id':'DEMO-B','mode':'NORMAL','scope':'B'});call(p+'/context',{'expected_revision':rev+1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'});assert call(p+'/evaluate',{'expected_revision':rev+2})['issue']=='ESCALATE';checks.append('aba_invalidates_reviewed_evidence')
                return {'status':'PASS_HTTP_REAL_G5E1' if real else 'PASS_HTTP_FIXTURE_G5E1','checks':checks,'checks_passed':len(checks),'model_status':d['model_status'],'metrics':d['metrics'],'backend':'postgres-test' if dsn else 'sqlite-test','synthetic_only':True}
        finally:server.should_exit=True;thread.join(15);sock.close()
