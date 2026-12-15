"""Two isolated visitors via loopback HTTP; real models only for the CLI PASS.
Diagnostic revision: retain both outcomes even if the concurrent path fails.
No secrets, raw reports, review tickets, or response bodies in evidence.
"""
import argparse,json,re,socket,sys,threading,time,uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import httpx,uvicorn
from tools.release_g9a import preflight
from tools.maintenance_g6b2b import PathRunner
from apps.api.demo_9b3 import DemoGateway

class ProbeHTTPError(AssertionError):
    def __init__(self,entry):
        self.entry=entry
        super().__init__('HTTP_CONTRACT_MISMATCH')

def code_of(response):
    try:value=response.json().get('code')
    except (ValueError,AttributeError):return None
    return value if type(value) is str and re.fullmatch(r'[A-Z0-9_]{1,80}',value) else None

def failure(exc,stage):
    result={'stage':stage,'error_type':type(exc).__name__}
    if isinstance(exc,ProbeHTTPError):result['http']=exc.entry
    return result

class CookieRunner(PathRunner):
    def request(self,path,body=None,status=200):
        headers={'Idempotency-Key':uuid.uuid4().hex};start=time.perf_counter()
        method='GET' if body is None else 'POST'
        response=self.c.get(path,headers=headers) if body is None else self.c.post(path,json=body,headers=headers)
        entry={'method':method,'path':path.split('?')[0],'expected_status':status,'status':response.status_code,'code':code_of(response),'elapsed_ms':round((time.perf_counter()-start)*1000)}
        self.trace.append(entry)
        return response,entry
    def call(self,path,body=None,status=200):
        response,entry=self.request(path,body,status)
        if response.status_code!=status:raise ProbeHTTPError(entry)
        return response.json()


def evaluate(checks):
    e=checks.get('embedding',{});v=checks.get('llm',{});m=checks.get('manual_during_inference',{});q=checks.get('second_ai_request',{})
    real=e.get('status')=='REAL_LOCAL_INFERENCE' and e.get('calls',0)>0 and v.get('model_status')=='REAL_LOCAL_LLM'
    nominal=real and e.get('hits',0)>0 and v.get('status')=='PROPOSALS' and [(x['code'],x['value']) for x in v.get('proposals',[])]==[('C1',True),('C2',False)] and v.get('persisted') is False and v.get('requires_human_confirmation') is True and checks.get('first_incident_unchanged') is True
    if not nominal or checks.get('errors') or (m and not m.get('changed')) or (q.get('overlap_confirmed') and (q.get('status'),q.get('code'))!=(429,'AI_BUSY_RETRY_OR_MANUAL')):return real,'FAIL_G9B3_REAL_MODELS'
    if not checks.get('observed_ai_busy') or not m.get('completed_while_busy') or not q.get('overlap_confirmed'):
        # An observed incorrect rejection is a failure even if the overlap ended.
        if q and q.get('status') not in (200,429):return real,'FAIL_G9B3_REAL_MODELS'
        if q.get('status')==429 and q.get('code')!='AI_BUSY_RETRY_OR_MANUAL':return real,'FAIL_G9B3_REAL_MODELS'
        return real,'INCONCLUSIVE_G9B3_MODEL_OVERLAP'
    if m.get('changed') and q.get('status')==429 and q.get('code')=='AI_BUSY_RETRY_OR_MANUAL':return real,'PASS_G9B3_REAL_MODELS_CONCURRENCY_SMOKE'
    return real,'FAIL_G9B3_REAL_MODELS'


def run_protocol(base,app,emb):
    checks={'errors':[]};headers={'X-REKOA-Demo':'1','Origin':base};qa=qb=None;stage='open_sessions'
    try:
        with httpx.Client(base_url=base,headers=headers,timeout=180,trust_env=False) as ca,httpx.Client(base_url=base,headers=headers,timeout=180,trust_env=False) as cb:
            qa=CookieRunner(ca,'','LAB-AI-01');qb=CookieRunner(cb,'','LAB-AI-01')
            for runner in (qa,qb):runner.call('/demo/open',{'entry':'ai'},201)
            stage='prepare_sessions';qa.qualify();qb.qualify();before=qa.read();before_b=qb.read()
            stage='embedding';start=time.perf_counter();d=qa.call('/ai/retrieval?q=physical%20intervention%20forbidden');checks['embedding']={'status':d['semantic_status'],'hits':len(d['hits']),'elapsed_ms':round((time.perf_counter()-start)*1000),'calls':emb.calls}
            stage='concurrent_inference';start=time.perf_counter()
            with ThreadPoolExecutor(max_workers=1) as pool:
                job=pool.submit(qa.call,'/ai/incidents/LAB-AI-01/review-preview',{'expected_revision':qa.rev});deadline=time.monotonic()+20
                while not app.ai_busy and not job.done() and time.monotonic()<deadline:time.sleep(.005)
                overlap=app.ai_busy and not job.done();checks['observed_ai_busy']=overlap
                if overlap:
                    # No automatic retries: keep any HTTP rejection visible.
                    # Check admission early, independently of the manual write.
                    try:
                        q,entry=qb.request('/ai/retrieval?q=physical%20intervention%20forbidden',status=429)
                        checks['second_ai_request']={'status':q.status_code,'code':entry['code'],'overlap_confirmed':app.ai_busy and not job.done()}
                    except Exception as exc:checks['errors'].append(failure(exc,'second_ai_request'))
                    manual_start=time.perf_counter();m={'changed':False,'completed_while_busy':False};checks['manual_during_inference']=m
                    try:
                        qb.obs('C1');after_b=qb.read();m['changed']=after_b['revision']>before_b['revision'];m['completed_while_busy']=app.ai_busy and not job.done()
                    except Exception as exc:checks['errors'].append(failure(exc,'manual_during_inference'))
                    finally:m['elapsed_ms']=round((time.perf_counter()-manual_start)*1000)
                # Always retrieve A's outcome, even when B failed.
                try:
                    v=job.result();checks['llm']={'status':v['status'],'reason':v.get('reason'),'model_status':v['model_status'],'proposals':[{'code':x['code'],'value':x['value']} for x in v['proposals']],'persisted':v['persisted'],'requires_human_confirmation':v['requires_human_confirmation'],'elapsed_ms':round((time.perf_counter()-start)*1000)}
                except Exception as exc:checks['errors'].append(failure(exc,'first_llm_result'))
            stage='first_incident_unchanged';checks['first_incident_unchanged']=qa.read()==before
    except Exception as exc:checks['errors'].append(failure(exc,stage))
    finally:checks['http_trace']={'visitor_a':qa.trace if qa else [],'visitor_b':qb.trace if qb else []}
    return checks


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model-dir',required=True);p.add_argument('--llm-dir',required=True);p.add_argument('--threads',type=int,default=2);p.add_argument('--out',default='evidence/local/g9b3_models.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    r={'release':'0.9.3','validation_revision':'hotfix1','timestamp_utc':datetime.now(timezone.utc).isoformat(),'status':'FAIL_G9B3_REAL_MODELS','synthetic_only':True,'industrial_validation':False,'real_model_inference_executed':False,'checks':{}};llm=server=thread=sock=None;stage='preflight'
    try:
        info,h=preflight(model_dir=a.model_dir,llm_dir=a.llm_dir,threads=a.threads);r['models']=info['models'];stage='model_initialization'
        from packages.retrieval.local_embedding import LocalEmbedding
        from packages.extraction.local_llm import LocalLLM
        emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        stage='server_start';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(16);base='http://127.0.0.1:'+str(sock.getsockname()[1]);app=DemoGateway(h,emb,llm,count=0,origin=base,access='open');app.take_admin_secret()
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,proxy_headers=False,log_level='error'));thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start();end=time.monotonic()+15
        while not server.started and time.monotonic()<end:time.sleep(.03)
        if not server.started:raise RuntimeError('SERVER_NOT_STARTED')
        stage='protocol';r['checks']=run_protocol(base,app,emb);r['real_model_inference_executed'],r['status']=evaluate(r['checks'])
    except Exception as exc:r['error']=failure(exc,stage)
    finally:
        if server:server.should_exit=True
        if thread:thread.join(20)
        if sock:sock.close()
        if llm:llm.close()
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
