from pathlib import Path
from fastapi import Header,Body
from fastapi.responses import FileResponse
from apps.api.pcm_5c1 import create_pcm_app as previous
from packages.application.service import reject,fields
from packages.extraction.review import Review
STATIC=Path(__file__).resolve().parents[1]/'pcm_5c2'
def create_pcm_app(service,embedder=None,llm=None):
    app=previous(service,embedder,llm);app.title='REKOA G5c2 — DEMO';app.version='0.6.4';review=Review(service,llm);app.state.review=review
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.post('/ai/incidents/{iid}/review-preview')
    def preview(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        fields(body,('expected_revision',));return review.preview(bearer(authorization),iid,body['expected_revision'])
    @app.post('/ai/incidents/{iid}/review')
    def commit(iid:str,body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)):
        return review.commit(bearer(authorization),iid,idempotency_key,body)
    @app.get('/ai/incidents/{iid}/reviews')
    def history(iid:str,authorization:str|None=Header(None)):
        return review.history(bearer(authorization),iid)
    return app
