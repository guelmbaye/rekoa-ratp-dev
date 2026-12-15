from pathlib import Path
from fastapi import Header
from fastapi.responses import FileResponse
from apps.api.pcm_6b2b import create_pcm_app as previous
from packages.application.service import reject
from tools.adaptive_g6b2c import qualification,history_access,History
STATIC=Path(__file__).resolve().parents[1]/'pcm_6b2c'
def create_pcm_app(service,history=None):
    app=previous(service);app.title='REKOA — Qualification adaptative';app.version='0.7.5';history=history or History()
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
    @app.get('/maintenance/incidents/{iid}/qualification')
    def adaptive(iid:str,revision:int,authorization:str|None=Header(None)):
        return qualification(service,bearer(authorization),iid,revision)
    @app.get('/maintenance/incidents/{iid}/history')
    def search(iid:str,revision:int,equipment:str|None=None,reason:str|None=None,authorization:str|None=Header(None)):
        return history_access(service,bearer(authorization),iid,revision,history,equipment,reason)
    return app
