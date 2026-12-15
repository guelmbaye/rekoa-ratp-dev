"""Add a read-only safety notice to the G8c presentation, preserving its API."""
from fastapi import Header
from fastapi.responses import FileResponse,HTMLResponse
from apps.api.pcm_8c import create_pcm_app as base,ROOT
from packages.application.service import reject
from packages.application.safety_notice_g8d import safety_notice
from packages.extraction.local_llm import LocalLLM
STATIC=ROOT/'apps/pcm_8d'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    app=base(service,history,embedder,llm);app.version='0.8.7';app.title='REKOA — Cohérence documentaire et sécurité'
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"'))
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.get('/maintenance/incidents/{iid}/safety-notice')
    def notice(iid:str,revision:int,authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return safety_notice(app.state.technical_memory.view(authorization[7:],iid,revision))
    return app
