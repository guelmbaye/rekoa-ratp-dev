from pathlib import Path
from fastapi import Header
from fastapi.responses import FileResponse
from apps.api.pcm_5b1 import create_pcm_app as previous
from packages.application.service import reject
from packages.retrieval.hybrid_pg import retrieve_pg
STATIC=Path(__file__).resolve().parents[1]/'pcm_5b2'
def create_pcm_app(service,embedder=None):
    app=previous(service,embedder);app.title='REKOA G5b2 — DEMO';app.version='0.6.2'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css','/ai/retrieval')]
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.get('/ai/retrieval')
    def retrieval(q:str,iid:str|None=None,revision:int|None=None,authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return retrieve_pg(service,authorization[7:],q,iid,revision,embedder=embedder)
    return app
