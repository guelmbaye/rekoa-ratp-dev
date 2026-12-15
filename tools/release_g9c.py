"""G9c single-worker loopback rehearsal or explicit HTTPS proxy candidate; no public bind."""
import argparse,json,sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_g9a import preflight,write_session_file
from apps.api.demo_9b3 import DemoGateway
from apps.api.proxy_g9c import ProxyBoundary

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');p.add_argument('--model-dir');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--port',type=int,default=8765);p.add_argument('--access',choices=['open','invitation'],default=os.environ.get('REKOA_DEMO_ACCESS','invitation'));p.add_argument('--invitations',type=int);p.add_argument('--ttl',type=int,default=3600);p.add_argument('--invite-ttl',type=int,default=3600);p.add_argument('--check-only',action='store_true');g=p.add_mutually_exclusive_group();g.add_argument('--session-file');g.add_argument('--local-print-invites',action='store_true');p.add_argument('--profile',choices=['rehearsal','proxy-candidate'],default='rehearsal');a=p.parse_args()
    if a.profile=='proxy-candidate' and (not a.session_file and not a.check_only):p.error('proxy candidate requires private session file')
    if a.access not in ('open','invitation'):p.error('invalid access mode')
    if a.invitations is None:a.invitations=0 if a.access=='open' else 2
    if not a.check_only and not (a.session_file or a.local_print_invites):p.error('select private POSIX session file or explicit local terminal output')
    if not (0 if a.access=="open" else 1)<=a.invitations<=8 or not 60<=a.ttl<=28800 or not 60<=a.invite_ttl<=86400:p.error('invalid session limits')
    try:r,h=preflight(a.outage_csv,a.require_october_export,a.model_dir,a.llm_dir,a.port,a.threads)
    except Exception as e:print(json.dumps({'status':'FAIL_G9C_PREFLIGHT','error_type':type(e).__name__}));return 1
    r.update(release='0.9.4',profile=a.profile,public_release_authorized=False,visitor_databases='TEMPORARY_SQLITE_PER_VISITOR',demo_access=a.access,invitation_count=a.invitations,session_ttl=a.ttl,invitation_ttl=a.invite_ttl,worker_count=1)
    print(json.dumps(r,indent=2,ensure_ascii=False),flush=True)
    if a.check_only:return 0
    emb=llm=app=None
    try:
        if a.model_dir:
            from packages.retrieval.local_embedding import LocalEmbedding
            from packages.extraction.local_llm import LocalLLM
            emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        app=DemoGateway(h,emb,llm,count=a.invitations,ttl=a.ttl,invite_ttl=a.invite_ttl,access=a.access,origin='https://rekoa.e-ntsi.com' if a.profile=='proxy-candidate' else f'http://127.0.0.1:{a.port}')
        invites={'admin_secret':app.take_admin_secret(),'invitations':app.take_invitations()}
        if a.session_file:write_session_file(a.session_file,invites)
        else:print('LOCAL ONLY — never share logs or screenshots containing these codes',flush=True);print(json.dumps(invites),flush=True)
        del invites
        import uvicorn
        uvicorn.run(ProxyBoundary(app,'rekoa.e-ntsi.com',a.port) if a.profile=='proxy-candidate' else app,host='127.0.0.1',port=a.port,workers=1,access_log=False,proxy_headers=False,limit_concurrency=16,timeout_keep_alive=5,timeout_graceful_shutdown=240)
    finally:
        if app:app.close()
        if llm:llm.close()
    return 0
if __name__=='__main__':raise SystemExit(main())
