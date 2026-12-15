"""G9a presentation and read-only status summary. No new operational authority."""
from fastapi import Header
from fastapi.responses import FileResponse,HTMLResponse
from apps.api.pcm_8g import create_pcm_app as base,ROOT
from packages.application.service import reject,Rejection
from packages.application.safety_notice_g8d import safety_notice
from packages.extraction.local_llm import LocalLLM
STATIC=ROOT/'apps/pcm_9a'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    app=base(service,history,embedder,llm);app.version='0.9.0';app.title='REKOA — Demonstration Release Candidate'
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"'))
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.get('/workspace/demo-status')
    def demo_status(authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        token=authorization[7:]; rows=service.list_incidents(token)['incidents'];result=[]
        for x in rows:
            status='NOT_VISIBLE_OR_STALE'
            if x['access']=='OWNER':
                try:status=safety_notice(app.state.technical_memory.view(token,x['incident_id'],x['revision']))['status']
                except Rejection as exc:
                    if exc.status not in (403,404,409):raise
            result.append({'incident_id':x['incident_id'],'revision':x['revision'],'documentary_state':x['state'],'safety_status':status,'physical_safety_verified':False,'return_to_service_verified':False})
        return {'incidents':result,'scope':'CALLER_VISIBLE_SAVED_REPORTS_ONLY','snapshot_atomic':False,'synthetic_only':True,'operational_authorization':False}
    return app
