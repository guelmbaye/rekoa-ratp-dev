"""Release candidate launcher: no installation, downloads, OT or external bind."""
import argparse, hashlib, importlib.metadata as md, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.adaptive_g6b2c import History
OCTOBER='bdaa514f2d8ea09925fa1114f8b04e1d509e7fb82822773db279623d110221ba'

def preflight(mode='pcm',csv=None,require_october=False,model_dir=None,llm_dir=None,port=8765,threads=2):
    if mode not in ('pcm','ai') or not 1024<=port<=65535 or not 1<=threads<=4:raise ValueError('INVALID_LAUNCH_CONFIG')
    if mode=='ai' and (not model_dir or not llm_dir or csv or require_october):raise ValueError('AI_MODE_REQUIRES_BOTH_MODELS_AND_NO_CSV')
    if mode=='pcm' and (model_dir or llm_dir):raise ValueError('MODELS_REQUIRE_AI_MODE')
    pkg=verify(ROOT,ROOT/'manifest.json')
    if pkg['errors']:raise ValueError('PACKAGE_INTEGRITY_FAILED')
    if sys.version_info[:2] not in ((3,12),(3,13)):raise ValueError('PYTHON_312_OR_313_REQUIRED')
    deps={name:md.version(name) for name in ('fastapi','uvicorn','httpx')}
    history=History(csv) if mode=='pcm' else History()
    h=history.summary();matched=h.get('input_sha256')==OCTOBER
    if require_october and not matched:raise ValueError('OCTOBER_CSV_DIGEST_MISMATCH')
    models={}
    if mode=='ai':
        from packages.retrieval.local_embedding import verify_lock
        from packages.extraction.model_lock import verify as verify_llm
        for name,path,check in [('embedding',model_dir,verify_lock),('llm',llm_dir,verify_llm)]:
            p=Path(path).resolve(strict=True)
            if p.is_relative_to(ROOT):raise ValueError('MODELS_MUST_BE_OUTSIDE_RELEASE')
            ident=check(p);models[name]={k:ident[k] for k in ('model_id','revision')}
        deps.update({name:md.version(name) for name in ('torch','transformers','safetensors')})
    report={'status':'PASS_RELEASE_PREFLIGHT','release':'0.8.3','mode':mode,'package':pkg,'python':sys.version.split()[0],'dependencies':deps,'host':'127.0.0.1','port':port,'history':h,'matches_october_export':matched,'models':models,'real_model_inference_executed':False,'temporary_database':True,'industrial_validation':False,'os_isolation_verified':False}
    return report,history

def run_pcm(history,port):
    import uvicorn
    from tools.demo_g4b import demo
    from tools.maintenance_g6b2b import seed
    from apps.api.pcm_8a import create_pcm_app
    from packages.application.technical_memory_diff import seed_publication
    with demo() as (s,t):
        app=create_pcm_app(s,history);seed_publication(app.state.information,t);token=seed(s,app,t)
        print('REKOA RC 0.8.3 — poste PCM — atelier temporaire, sans LLM.',flush=True)
        print('Historique informatif : '+history.summary()['status'],flush=True)
        print('AGENT-A: '+token,flush=True);print(f'http://127.0.0.1:{port}',flush=True)
        uvicorn.run(app,host='127.0.0.1',port=port,access_log=False)

def run_ai(model_dir,llm_dir,threads,port):
    import uvicorn
    from tools.demo_g4b import demo
    from apps.api.pcm_8a import create_ai_app as create_pcm_app
    from packages.retrieval.local_embedding import LocalEmbedding
    from packages.extraction.local_llm import LocalLLM
    from tools.seed_g5e4 import seed_information
    embedding=LocalEmbedding(model_dir,threads)
    with demo() as (s,t):
        llm=LocalLLM(llm_dir,threads,persistent=True)
        try:
            app=create_pcm_app(s,embedding,llm);seed_information(app.state.information,t)
            s.create(t['AGENT-A'],'RC-AI-01',{'incident_id':'INC-DEMO-01','report':"La référence de l'équipement est lisible. La fiche de suivi est indisponible."});s.grant('INC-DEMO-01','AGENT-A','EXPORT')
            for actor in t:
                if actor!='AGENT-A':s.revoke(actor)
            print('REKOA RC 0.8.3 — atelier IA G5e4 distinct, modèle local réel; aucune autorisation industrielle.',flush=True)
            print('AGENT-A: '+t['AGENT-A'],flush=True);print(f'http://127.0.0.1:{port}',flush=True)
            uvicorn.run(app,host='127.0.0.1',port=port,access_log=False)
        finally:llm.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['pcm','ai'],default='pcm');p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');p.add_argument('--model-dir');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--port',type=int,default=8765);p.add_argument('--check-only',action='store_true');p.add_argument('--out',default='evidence/local/release_8a_preflight.json');a=p.parse_args()
    out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    try:r,h=preflight(a.mode,a.outage_csv,a.require_october_export,a.model_dir,a.llm_dir,a.port,a.threads)
    except Exception as e:
        print(json.dumps({'status':'FAIL_RELEASE_PREFLIGHT','type':type(e).__name__,'error':str(e)[:300]},ensure_ascii=False));return 1
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2),flush=True)
    if not a.check_only:
        if a.mode=='pcm':run_pcm(h,a.port)
        else:run_ai(a.model_dir,a.llm_dir,a.threads,a.port)
    return 0
if __name__=='__main__':raise SystemExit(main())
