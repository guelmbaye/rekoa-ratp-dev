"""Run both locked models in the G9a application, on synthetic data only."""
import argparse,json,sys,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_g9a import preflight,seed_unified,seed_escalator
from tools.demo_g8g import demo
from apps.api.pcm_9a import create_pcm_app
from tools.maintenance_g6b2b import PathRunner
from fastapi.testclient import TestClient

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model-dir',required=True);p.add_argument('--llm-dir',required=True);p.add_argument('--threads',type=int,default=2);p.add_argument('--out',default='evidence/local/g9a_models.json');a=p.parse_args()
    out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    r={'release':'0.9.0','timestamp_utc':datetime.now(timezone.utc).isoformat(),'status':'FAIL_G9A_REAL_MODELS','synthetic_only':True,'industrial_validation':False,'os_isolation_verified':False,'real_model_inference_executed':False,'checks':{}};llm=None
    try:
        info,h=preflight(model_dir=a.model_dir,llm_dir=a.llm_dir,threads=a.threads);r['models']=info['models']
        from packages.retrieval.local_embedding import LocalEmbedding
        from packages.extraction.local_llm import LocalLLM
        emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        with demo() as (s,t):
            app=create_pcm_app(s,h,emb,llm);token=seed_unified(s,app,t)
            with TestClient(app) as c:
                path='/ai/incidents/LAB-AI-01';q=PathRunner(c,token,'LAB-AI-01');q.qualify();before=q.read();start=time.perf_counter();d=q.call('/ai/retrieval?q=physical%20intervention%20forbidden');r['checks']['embedding']={'status':d['semantic_status'],'hits':len(d['hits']),'elapsed_ms':round((time.perf_counter()-start)*1000),'calls':emb.calls};start=time.perf_counter();v=q.call(path+'/review-preview',{'expected_revision':q.rev});r['checks']['llm']={'model_status':v['model_status'],'status':v['status'],'proposals':[{'code':x['code'],'value':x['value']} for x in v['proposals']],'elapsed_ms':round((time.perf_counter()-start)*1000),'persisted':v['persisted'],'requires_human_confirmation':v['requires_human_confirmation']};r['checks']['incident_unchanged']=q.read()==before
                r['real_model_inference_executed']=d['semantic_status']=='REAL_LOCAL_INFERENCE' and emb.calls>0 and v['model_status']=='REAL_LOCAL_LLM'
                if r['real_model_inference_executed'] and d['hits'] and [(x['code'],x['value']) for x in v['proposals']]==[('C1',True),('C2',False)] and v['requires_human_confirmation'] and not v['persisted'] and r['checks']['incident_unchanged']:r['status']='PASS_G9A_REAL_MODELS_SMOKE'
    except Exception as e:r['error_type']=type(e).__name__
    finally:
        if llm:llm.close()
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2,ensure_ascii=False));return int(r['status']!='PASS_G9A_REAL_MODELS_SMOKE')
if __name__=='__main__':raise SystemExit(main())
