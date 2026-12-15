from pathlib import Path
from fastapi import Header, Body
from fastapi.responses import FileResponse
from apps.api.pcm_6b2d import create_pcm_app as previous
from packages.application.technical_memory_diff import TechnicalMemory
from packages.application.service import reject
STATIC=Path(__file__).resolve().parents[1]/'pcm_6b2f'
def create_pcm_app(service,history=None):
    app=previous(service,history);app.title='REKOA — Différenciation des signalements';app.version='0.7.8'
    memory=TechnicalMemory(service,app.state.information);memory.migrate();app.state.technical_memory=memory
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css','/maintenance/incidents/{iid}/technical-review')]
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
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
