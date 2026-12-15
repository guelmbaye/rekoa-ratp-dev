"""Real locked models, two isolated visitors via loopback HTTP. No industrial or load-test claim."""
import argparse,json,socket,sys,threading,time,uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import httpx,uvicorn
from tools.release_g9a import preflight
from tools.maintenance_g6b2b import PathRunner
from apps.api.demo_9b2 import DemoGateway
class CookieRunner(PathRunner):
    def call(self,path,body=None,status=200):
        headers={'Idempotency-Key':uuid.uuid4().hex}
        r=self.c.get(path,headers=headers) if body is None else self.c.post(path,json=body,headers=headers)
        if r.status_code!=status:raise AssertionError('UNEXPECTED_STATUS_'+str(r.status_code))
        return r.json()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model-dir',required=True);p.add_argument('--llm-dir',required=True);p.add_argument('--threads',type=int,default=2);p.add_argument('--out',default='evidence/local/g9b2_models.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    r={'release':'0.9.2','status':'FAIL_G9B2_REAL_MODELS','synthetic_only':True,'industrial_validation':False,'real_model_inference_executed':False,'checks':{}};llm=server=thread=sock=None
    try:
        info,h=preflight(model_dir=a.model_dir,llm_dir=a.llm_dir,threads=a.threads);r['models']=info['models']
        from packages.retrieval.local_embedding import LocalEmbedding
        from packages.extraction.local_llm import LocalLLM
        emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(16);base='http://127.0.0.1:'+str(sock.getsockname()[1]);app=DemoGateway(h,emb,llm,count=2,origin=base);inv=app.take_invitations();app.take_admin_secret()
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,proxy_headers=False,log_level='error'));thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start();end=time.monotonic()+15
        while not server.started and time.monotonic()<end:time.sleep(.03)
        assert server.started
        headers={'X-REKOA-Demo':'1','Origin':base}
        with httpx.Client(base_url=base,headers=headers,timeout=180,trust_env=False) as ca,httpx.Client(base_url=base,headers=headers,timeout=180,trust_env=False) as cb:
            for c,i in [(ca,0),(cb,1)]:assert c.post('/demo/activate',json={'invitation':inv[i]['code'],'scenario':'elevator'}).status_code==201
            qa=CookieRunner(ca,'','LAB-AI-01');qb=CookieRunner(cb,'','LAB-AI-01');qa.qualify();qb.qualify();before=qa.read();before_b=qb.read()
            start=time.perf_counter();d=qa.call('/ai/retrieval?q=physical%20intervention%20forbidden');r['checks']['embedding']={'status':d['semantic_status'],'hits':len(d['hits']),'elapsed_ms':round((time.perf_counter()-start)*1000),'calls':emb.calls}
            start=time.perf_counter()
            with ThreadPoolExecutor(max_workers=1) as pool:
                job=pool.submit(qa.call,'/ai/incidents/LAB-AI-01/review-preview',{'expected_revision':qa.rev});deadline=time.monotonic()+20
                while not app.ai_busy and not job.done() and time.monotonic()<deadline:time.sleep(.005)
                overlap=app.ai_busy and not job.done();r['checks']['observed_ai_busy']=overlap
                if overlap:
                    # Other visitor manual read and write while model busy.
                    manual_start=time.perf_counter();qb.obs('C1');r['checks']['manual_during_inference']={'changed':qb.read()!=before_b,'completed_while_busy':app.ai_busy and not job.done(),'elapsed_ms':round((time.perf_counter()-manual_start)*1000)}
                    q=cb.get('/ai/retrieval?q=physical%20intervention%20forbidden');r['checks']['second_ai_request']={'status':q.status_code,'code':q.json().get('code')}
                v=job.result()
            r['checks']['llm']={'status':v['status'],'reason':v.get('reason'),'model_status':v['model_status'],'proposals':[{'code':x['code'],'value':x['value']} for x in v['proposals']],'persisted':v['persisted'],'requires_human_confirmation':v['requires_human_confirmation'],'elapsed_ms':round((time.perf_counter()-start)*1000)};r['checks']['first_incident_unchanged']=qa.read()==before
            r['real_model_inference_executed']=d['semantic_status']=='REAL_LOCAL_INFERENCE' and emb.calls>0 and v['model_status']=='REAL_LOCAL_LLM'
            if r['real_model_inference_executed'] and d['hits'] and [(x['code'],x['value']) for x in v['proposals']]==[('C1',True),('C2',False)] and not v['persisted'] and v['requires_human_confirmation'] and r['checks']['first_incident_unchanged'] and r['checks'].get('manual_during_inference',{}).get('completed_while_busy') and r['checks'].get('manual_during_inference',{}).get('changed') and r['checks'].get('second_ai_request',{}).get('code')=='AI_BUSY_RETRY_OR_MANUAL':r['status']='PASS_G9B2_REAL_MODELS_CONCURRENCY_SMOKE'
            elif r['real_model_inference_executed'] and not r['checks'].get('manual_during_inference',{}).get('completed_while_busy'):r['status']='INCONCLUSIVE_G9B2_MODEL_OVERLAP'
    except Exception as e:r['error_type']=type(e).__name__
    finally:
        if server:server.should_exit=True
        if thread:thread.join(20)
        if sock:sock.close()
        if llm:llm.close()
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
