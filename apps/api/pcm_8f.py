"""G8f presentation and audited local export; all G2 routes inherited."""
from fastapi import Header,Body
from fastapi.responses import FileResponse,HTMLResponse
from apps.api.pcm_8e import create_pcm_app as base, ROOT
from packages.application.escalation_g8f import EscalationService
from packages.application.service import reject
from packages.extraction.local_llm import LocalLLM
STATIC=ROOT/'apps/pcm_8f'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    if not isinstance(service,EscalationService):raise TypeError('G8f requires EscalationService')
    app=base(service,history,embedder,llm);app.version='0.8.9';app.title='REKOA — Escalade intelligente'
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"'))
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.post('/workspace/incidents/{iid}/escalation-export')
    def export(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return service.export_escalation(authorization[7:],iid,body)
    return app
