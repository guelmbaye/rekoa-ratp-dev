"""Add a read-only safety notice to the G8c presentation, preserving its API."""
from fastapi import Header,Body
from fastapi.responses import FileResponse,HTMLResponse
from apps.api.pcm_8d import create_pcm_app as base,ROOT
from packages.application.technical_memory_g8e import TechnicalMemory
from packages.application.service import reject
from packages.application.safety_notice_g8d import safety_notice
from packages.extraction.local_llm import LocalLLM
STATIC=ROOT/'apps/pcm_8e'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    app=base(service,history,embedder,llm);app.version='0.8.8';app.title='REKOA — Intelligence documentaire de maintenance'
    memory=TechnicalMemory(service,app.state.information);memory.migrate();app.state.technical_memory=memory
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css','/maintenance/incidents/{iid}/safety-notice','/maintenance/incidents/{iid}/technical-review','/maintenance/incidents/{iid}/technical-memory')]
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
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.post('/maintenance/incidents/{iid}/technical-review')
    def review(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        return memory.evaluate(bearer(authorization),iid,body)
    @app.post('/maintenance/incidents/{iid}/technical-memory',status_code=201)
    def save(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        return memory.evaluate(bearer(authorization),iid,body,save=True)
    @app.get('/maintenance/incidents/{iid}/technical-memory')
    def view(iid:str,revision:int,authorization:str|None=Header(None)):
        return memory.view(bearer(authorization),iid,revision)
    return app
