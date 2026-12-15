"""One loopback server; optional locked offline models and optional real history."""
import argparse,json,sys,os,stat,importlib.metadata as md
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.adaptive_g6b2c import History
from tools.release_g8a import OCTOBER
from tools.demo_g8g import demo
from tools.maintenance_g6b2b import seed
from tools.seed_g5e4 import seed_information
from packages.application.technical_memory_diff import seed_publication
from packages.application.technical_memory_g8e import seed_publication as seed_v2
from apps.api.pcm_9a import create_pcm_app
REPORT="La référence de l'équipement est lisible. La fiche de suivi est indisponible."
def seed_unified(s,app,t):
    seed_publication(app.state.information,t);seed_v2(app.state.information,t);seed_information(app.state.information,t)
    token=seed(s,app,t)
    s.create(token,'CREATE-LAB-AI-01',{'incident_id':'LAB-AI-01','report':REPORT});s.grant('LAB-AI-01','AGENT-A','EXPORT')
    return token

def seed_escalator(s,app):
    from packages.application.technical_memory_g8g import seed_publication
    t={name:s.provision(name,['R-B'],grants) for name,grants in [('AUTHOR-B',['READ','AUTHOR']),('APPROVER-B',['READ','APPROVE']),('PUBLISHER-B',['READ','PUBLISH'])]}
    seed_publication(app.state.information,t)
    for name in t:s.revoke(name)
    token=s.provision('AGENT-B',['R-B'],['READ','CHECK','GUIDE'])
    s.create(token,'CREATE-LAB-ESC-01',{'incident_id':'LAB-ESC-01','report':'EXERCICE FICTIF. Escalator de station signalé indisponible. Compte rendu incomplet ; aucune cause ni remise en service établie.'})
    s.grant('LAB-ESC-01','AGENT-B','EXPORT')
    return token

def preflight(csv=None,require_october=False,model_dir=None,llm_dir=None,port=8765,threads=2):
    if (model_dir is None)!=(llm_dir is None):raise ValueError('BOTH_MODELS_OR_NEITHER')
    if not 1024<=port<=65535 or not 1<=threads<=4:raise ValueError('INVALID_LAUNCH_CONFIG')
    pkg=verify(ROOT,ROOT/'manifest.json')
    if pkg['errors']:raise ValueError('PACKAGE_INTEGRITY_FAILED')
    if sys.version_info[:2] not in ((3,12),(3,13)):raise ValueError('PYTHON_312_OR_313_REQUIRED')
    h=History(csv);summary=h.summary();matched=summary.get('input_sha256')==OCTOBER
    if require_october and not matched:raise ValueError('OCTOBER_CSV_DIGEST_MISMATCH')
    models={};deps={n:md.version(n) for n in ('fastapi','uvicorn','httpx')}
    if model_dir:
        from packages.retrieval.local_embedding import verify_lock
        from packages.extraction.model_lock import verify as verify_llm
        for name,directory,fn in [('embedding',model_dir,verify_lock),('llm',llm_dir,verify_llm)]:
            p=Path(directory).resolve(strict=True)
            if p.is_relative_to(ROOT):raise ValueError('MODELS_MUST_BE_OUTSIDE_RELEASE')
            ident=fn(p);models[name]={k:ident[k] for k in ('model_id','revision')}
        deps.update({n:md.version(n) for n in ('torch','transformers','safetensors')})
    return {'status':'PASS_UNIFIED_PREFLIGHT','release':'0.9.0','mode':'LOCAL_MODELS_CONFIGURED' if models else 'MANUAL_DOCUMENTARY','package':pkg,'python':sys.version.split()[0],'dependencies':deps,'host':'127.0.0.1','port':port,'history':summary,'matches_october_export':matched,'models':models,'real_model_inference_executed':False,'temporary_database':True,'industrial_validation':False,'os_isolation_verified':False},h

def write_session_file(path,tokens):
    # POSIX private runtime directory only; never overwrite, never put secrets in logs.
    path=Path(path)
    if os.name!='posix' or not path.is_absolute() or path.parent.resolve()!=path.parent:raise ValueError('PRIVATE_POSIX_SESSION_PATH_REQUIRED')
    st=path.parent.stat()
    if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:raise ValueError('PRIVATE_SESSION_DIRECTORY_REQUIRED')
    if path.is_relative_to(ROOT):raise ValueError('SESSION_FILE_OUTSIDE_RELEASE_REQUIRED')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(tokens,f)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');p.add_argument('--model-dir');p.add_argument('--llm-dir');p.add_argument('--port',type=int,default=8765);p.add_argument('--threads',type=int,default=2);p.add_argument('--session-file',help='POSIX only; exclusive private file outside release');p.add_argument('--check-only',action='store_true');p.add_argument('--out',default='evidence/local/focus_preflight.json');a=p.parse_args()
    out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    try:r,h=preflight(a.outage_csv,a.require_october_export,a.model_dir,a.llm_dir,a.port,a.threads)
    except Exception as e:print(json.dumps({'status':'FAIL_UNIFIED_PREFLIGHT','error':str(e)[:300]}));return 1
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2,ensure_ascii=False),flush=True)
    if a.check_only:return 0
    import uvicorn
    emb=llm=None
    try:
        if a.model_dir:
            from packages.retrieval.local_embedding import LocalEmbedding
            from packages.extraction.local_llm import LocalLLM
            emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        with demo() as (s,t):
            app=create_pcm_app(s,h,emb,llm);token=seed_unified(s,app,t);token_b=seed_escalator(s,app)
            print('REKOA 0.9.0 — Maintenance multi-équipements — simulation locale, base temporaire.',flush=True)
            if a.session_file:write_session_file(a.session_file,{'AGENT-A':token,'AGENT-B':token_b})
            else:
                print('AGENT-A: '+token,flush=True);print('AGENT-B: '+token_b,flush=True)
            print(f'http://127.0.0.1:{a.port}',flush=True)
            uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False)
    finally:
        if llm:llm.close()
    return 0
if __name__=='__main__':raise SystemExit(main())
