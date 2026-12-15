"""Real loopback HTTP smoke test against the shipped app, no mock backend."""
import json,socket,sys,tempfile,threading,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import httpx,uvicorn
from tools.demo_g4b import demo
from apps.api.pcm_5b2 import create_pcm_app

def run(dsn=None,embedder=None):
    checks=[]
    with demo(dsn) as (s,tokens):
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]; server=uvicorn.Server(uvicorn.Config(create_pcm_app(s,embedder),log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=15) as c:
                def call(path,body=None,who='AGENT-A',status=200):
                    headers={'Authorization':'Bearer '+tokens[who],'Idempotency-Key':uuid.uuid4().hex};r=c.get(path,headers=headers) if body is None else c.post(path,headers=headers,json=body);assert r.status_code==status,(path,r.status_code,r.text);return r.json()
                for path,ct in [('/','text/html'),('/pcm.js','text/javascript'),('/pcm.css','text/css')]:
                    r=c.get(path);assert r.status_code==200 and ct in r.headers['content-type'] and 'default-src' in r.headers['content-security-policy'] and r.headers['cache-control']=='no-store'
                checks.append('static_assets_and_security_headers');assert c.get('/pcm/session').status_code==401;assert call('/pcm/session')['actor_id']=='AGENT-A';checks.append('session_guard'); assert c.get('/ai/retrieval?q=CHK-01').status_code==401; hit=call('/ai/retrieval?q=CHK-01')['hits'][0]; assert hit['source_ref']['section']=='S2' and hit['not_authorization'] and 'CHK-01' in hit['exact_excerpt']; assert call('/ai/retrieval?q=CHK-999')['status']=='ABSTAIN'; checks.append('retrieval_exact_citation_and_abstention')
                from urllib.parse import quote
                real=call('/ai/retrieval?q='+quote('no physical action'))
                assert real['ranking_backend']==('POSTGRES_FTS_PGVECTOR' if dsn and embedder else 'POSTGRES_FTS' if dsn else 'PYTHON_REFERENCE'),real
                checks.append('ranking_backend_verified')
                if embedder is not None:
                    assert real['semantic_status']=='REAL_LOCAL_INFERENCE',real
                    assert any(h['source_ref']['version_id']=='DEMO-P01-v2' and h['source_ref']['section']=='S3' and 'SEMANTIC' in h['retrieval_channels'] for h in real['hits']),real
                    assert all(h['not_authorization'] for h in real['hits']);checks.append('real_model_cross_language_retrieval')
                else:
                    assert real['semantic_status']=='NOT_CONFIGURED' and not real['hits'];checks.append('lexical_fallback_without_model')
                iid='INC-HTTP';path='/incidents/'+iid;call('/incidents',{'incident_id':iid,'report':'Fictif DEMO'},status=201);rev=0
                def cmd(action,**kw):
                    nonlocal rev
                    a=call(path+'/'+action,{'expected_revision':rev,**kw});rev=a['revision'];return a
                def ctx(asset,scope):return cmd('context',asset_id=asset,mode='NORMAL',scope=scope)
                def obs(code,tag):
                    cmd('evidence',code=code,value=True,evidence_id='P'+tag);cmd('confirmations',proposal_id='P'+tag,evidence_id='E'+tag,event_id='C'+tag,reason='DEMO')
                def evaluate(issue):
                    d=call(path+'/evaluate',{'expected_revision':rev});assert d['issue']==issue,d;return d
                cmd('begin');ctx('DEMO-A','A');obs('C1','1');obs('C2','2');a=evaluate('APPLICABLE');ctx('DEMO-B','B');evaluate('ESCALATE');ctx('DEMO-A','A');evaluate('ESCALATE');assert call(path+'/accept',{'expected_revision':rev,'decision_id':a['decision_id']},status=409)['code']=='STALE_DECISION';checks.append('aba_and_http_409')
                obs('C1','3');d=evaluate('NEED_EVIDENCE');info=call('/pcm/incidents/'+iid+'/check/'+d['decision_id']);assert info['observation_codes']==['C2'];assert info['check_id']=='CHK-01';assert 'CHK-01' in call('/documents/'+info['source_ref']['version_id'])['text'];cmd('checks/CHK-01/confirm',decision_id=d['decision_id'],code='C2',value=True,evidence_id='CHECK-E',event_id='CHECK-C');assert call('/pcm/incidents/'+iid+'/check/'+d['decision_id'],status=409)['code']=='STALE_DECISION';checks.append('check_metadata_and_freshness')
                d=evaluate('APPLICABLE');assert d['decision_id']!=a['decision_id'];cmd('accept',decision_id=d['decision_id']);g=call('/pcm/incidents/'+iid+'/guidance');assert g['status']=='CURRENT' and g['next_step']=='DEMO-STEP-01' and 'V1' in g['criteria_text'];assert call('/pcm/incidents/'+iid+'/guidance',who='LECTEUR-A',status=403)['code']=='FORBIDDEN';cmd('guidance-start',decision_id=d['decision_id']);cmd('steps/DEMO-STEP-01/confirm',decision_id=d['decision_id']);cmd('verification-request',decision_id=d['decision_id']);assert call(path+'/outcomes',{'expected_revision':rev,'decision_id':d['decision_id']},status=409)['code']=='OUTCOME_NOT_VERIFIED';cmd('outcome-confirm',decision_id=d['decision_id'],code='V1',value=True,evidence_id='OUT-E',event_id='OUT-C');assert cmd('outcomes',decision_id=d['decision_id'])['state']=='RESOLVED_VERIFIED';checks.append('guidance_and_verified_outcome')
                s.grant(iid,'AGENT-A','EXPORT');x=call('/workspace/incidents/'+iid+'/export',{'expected_revision':rev});from packages.contracts.validation import canonical_digest;assert canonical_digest(x['data'])==x['sha256'];s.grant(iid,'LECTEUR-A','SUMMARY');assert call('/workspace/incidents/'+iid,who='LECTEUR-A')['access']=='SHARED_SUMMARY';call('/workspace/incidents/'+iid+'/evidence',who='LECTEUR-A',status=404);checks.append('controlled_export_and_shared_summary')
                assert 'DEMO-P01-v2' in [v['version_id'] for v in call('/documents')['documents']];call('/knowledge/DEMO-P01-v3/submit',{'expected_revision':0,'reason':'DEMO'},who='AUTHOR-A');call('/knowledge/DEMO-P01-v3/approve',{'expected_revision':1,'reason':'DEMO'},who='APPROVER-A');call('/knowledge/DEMO-P01-v3/publish',{'expected_revision':2,'reason':'DEMO'},who='PUBLISHER-A');assert 'DEMO-P01-v3' in [v['version_id'] for v in call('/documents')['documents']];assert 'DEMO-P01-v2' not in [v['version_id'] for v in call('/documents')['documents']];assert call('/documents?q=CHK-01')['documents']==[];assert [v['version_id'] for v in call('/documents?q=CHK-03')['documents']]==['DEMO-P01-v3'];assert call('/ai/retrieval?q=CHK-01')['hits']==[]; assert call('/ai/retrieval?q=CHK-03')['hits'][0]['source_ref']['version_id']=='DEMO-P01-v3'; checks.append('publication_and_search')
                iid='INC-HTTP-ESC';path='/incidents/'+iid;call('/incidents',{'incident_id':iid,'report':'Fictif DEMO'},status=201);rev=0;cmd('begin');ctx('DEMO-B','B');d=evaluate('ESCALATE');status_path='/pcm/incidents/'+iid+'/escalation-status';assert call(status_path)['status']=='NOT_PREPARED';cmd('escalations',decision_id=d['decision_id']);assert call(status_path)=={'status':'PREPARED','revision':rev};call(status_path,who='LECTEUR-A',status=403);ctx('DEMO-A','A');assert call(status_path)['status']=='NOT_PREPARED';checks.append('prepared_escalation_resume_and_invalidation')
        finally:server.should_exit=True;thread.join(10);sock.close()
    return {'status':'PASS_HTTP_G5B2','checks':checks,'checks_passed':len(checks),'backend':'postgres-test' if dsn else 'sqlite-test','synthetic_only':True}
if __name__=='__main__':print(json.dumps(run(),indent=2))
