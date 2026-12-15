"""G5a: G4c backend, independently versioned retrieval UI and read-only API."""
from pathlib import Path
from fastapi import Header
from fastapi.responses import FileResponse
from apps.api.pcm_c import create_pcm_app as create_previous
from packages.application.service import reject
from packages.retrieval.service import retrieve
STATIC=Path(__file__).resolve().parents[1]/'pcm_5a'
def create_pcm_app(service):
    app=create_previous(service); app.title='REKOA G5a — DEMO'; app.version='0.6.0'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home(): return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js(): return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css(): return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.get('/ai/retrieval')
    def retrieval(q:str,iid:str|None=None,revision:int|None=None,authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '): reject(401,'UNAUTHENTICATED')
        return retrieve(service,authorization[7:],q,iid,revision)
    return app
