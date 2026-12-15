from pathlib import Path
from fastapi import Header, Body
from fastapi.responses import FileResponse
from apps.api.pcm_6b2c import create_pcm_app as previous
from tools.adaptive_g6b2c import History,history_access
from tools.industrial_g6b2d import inspect,history_mentions
from packages.application.service import reject
STATIC=Path(__file__).resolve().parents[1]/'pcm_6b2d'
def create_pcm_app(service,history=None):
    history=history or History();app=previous(service,history);app.title='REKOA — Connaissances techniques';app.version='0.7.6'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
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
        return inspect(service,bearer(authorization),iid,body)
    @app.get('/maintenance/incidents/{iid}/history-mentions')
    def mentions(iid:str,revision:int,authorization:str|None=Header(None)):
        history_access(service,bearer(authorization),iid,revision,history)
        return history_mentions(history)
    return app
