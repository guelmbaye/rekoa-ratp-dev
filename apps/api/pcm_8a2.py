"""Unified local demonstration: same service, session, database and G2 engine.
No new authorization route; reuse review and retrieval implementations.
"""
from pathlib import Path
from fastapi import Body, Header
from fastapi.responses import FileResponse, HTMLResponse
from apps.api.pcm_8a import create_pcm_app as base
from apps.api.pcm_5e3 import operational_retrieval
from packages.extraction.service import extract
from packages.application.service import reject, fields
from packages.extraction.local_llm import LocalLLM
ROOT=Path(__file__).resolve().parents[2]
STATIC=ROOT/'apps/pcm_8a2'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    if (embedder is None)!=(llm is None):raise ValueError('BOTH_MODELS_OR_NEITHER')
    app=base(service,history)
    app.title='REKOA — Poste de maintenance unifié';app.version='0.8.4'
    # Review endpoints already close over this exact Review instance, including
    # ticket/session/revision/role checks and transactional audit. Bind once.
    app.state.review.llm=llm
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    paths={'/','/pcm.js','/pcm.css','/ai/retrieval','/ai/incidents/{iid}/extraction-preview'}
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in paths]
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/')
    def home():
        html=(STATIC/'index.html').read_text(encoding='utf-8')
        return HTMLResponse(html.replace('data-ai="off"',f'data-ai="{mode}"'))
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    @app.get('/ai/retrieval')
    def retrieval(q:str,iid:str|None=None,revision:int|None=None,authorization:str|None=Header(None)):
        return operational_retrieval(service,bearer(authorization),q,iid,revision,embedder=embedder)
    @app.post('/ai/incidents/{iid}/extraction-preview')
    def preview(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        fields(body,('expected_revision',))
        return extract(service,bearer(authorization),iid,body['expected_revision'],llm)
    return app
