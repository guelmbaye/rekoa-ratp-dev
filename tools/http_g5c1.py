"""Real loopback HTTP preview; real model required separately from fixture tests."""
import socket,threading,time,uuid
import httpx,uvicorn
from tools.demo_g4b import demo
from apps.api.pcm_5c1 import create_pcm_app
from tests.unit.test_extraction import Fixture
from packages.extraction.local_llm import LocalLLM

def run(dsn=None,llm=None):
    real=type(llm) is LocalLLM
    if llm is None:llm=Fixture(('TRUE','FALSE','UNKNOWN'))
    with demo(dsn) as (s,t):
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];server=uvicorn.Server(uvicorn.Config(create_pcm_app(s,llm=llm),log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            if not server.started:raise RuntimeError('SERVER_NOT_READY')
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=(llm.timeout+30 if real else 15)) as c:
                def call(path,body=None,who='AGENT-A',expected=200):
                    headers={'Idempotency-Key':uuid.uuid4().hex}
                    if who:headers['Authorization']='Bearer '+t[who]
                    r=c.get(path,headers=headers) if body is None else c.post(path,json=body,headers=headers)
                    if r.status_code!=expected:raise RuntimeError('UNEXPECTED_HTTP_'+str(r.status_code))
                    return r.json()
                report='C1 est vrai. C2 est faux. C1 est inconnu. V1 est vrai.';iid='INC-LLM';path='/incidents/'+iid;preview='/ai/incidents/'+iid+'/extraction-preview'
                call('/incidents',{'incident_id':iid,'report':report},expected=201);call(path+'/begin',{'expected_revision':0});call(path+'/context',{'expected_revision':1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'})
                checks=[];call(preview,{'expected_revision':2},who=None,expected=401);call(preview,{'expected_revision':2},who='LECTEUR-A',expected=403);checks.append('authorization_before_inference')
                before=call(path);d=call(preview,{'expected_revision':2});expected_kind='REAL_LOCAL_LLM' if real else 'FIXTURE_ONLY';actual=[(x['code'],x['value']) for x in d['proposals']]
                expected=[('C1',True),('C2',False),('C1',None)]
                # Exact types checked: bool is not an integer or string; unknown is null.
                if d['model_status']!=expected_kind or d['status']!='PROPOSALS' or actual!=expected: return {'status':'FAIL_REAL_EXTRACTION' if real else 'FAIL_FIXTURE_EXTRACTION','observed_model_status':d['model_status'],'reason':d['reason'],'actual':actual,'expected':expected,'checks':checks,'checks_passed':len(checks),'synthetic_only':True}
                assert d['not_authorization'] and not d['persisted'] and all(report[p['start']:p['end']]==p['quote'] and p['requires_human_confirmation'] for p in d['proposals']);checks.append('model_labels_and_exact_provenance');assert d['proposals'][0]['divergent_candidates'] and d['proposals'][2]['divergent_candidates'] and not d['proposals'][0]['contradictory_candidates'];checks.append('divergent_unknown_visible');assert before==call(path);assert call(path+'/evaluate',{'expected_revision':2})['issue']=='ESCALATE';checks.append('preview_cannot_authorize_or_write');call(path+'/context',{'expected_revision':2,'asset_id':'DEMO-B','mode':'NORMAL','scope':'B'});call(preview,{'expected_revision':2},expected=409);checks.append('old_revision_rejected')
                call('/incidents',{'incident_id':'INC-NO','report':'Signalement sans code.'},expected=201);call('/incidents/INC-NO/begin',{'expected_revision':0});call('/incidents/INC-NO/context',{'expected_revision':1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'});empty=call('/ai/incidents/INC-NO/extraction-preview',{'expected_revision':2});assert empty['status']=='ABSTAIN' and empty['model_status']=='NOT_RUN';checks.append('no_candidate_abstention')
                return {'status':'PASS_REAL_LOCAL_LLM_EXTRACTION' if real else 'PASS_HTTP_FIXTURE_G5C1','checks':checks,'checks_passed':len(checks),'backend':'postgres-test' if dsn else 'sqlite-test','model':d['model'] if real else None,'metrics':d['metrics'] if real else None,'proposals':d['proposals'],'synthetic_only':True,'scope':'TECHNICAL_SMOKE_NOT_INDEPENDENT_EVALUATION'}
        finally:server.should_exit=True;thread.join(15);sock.close()
