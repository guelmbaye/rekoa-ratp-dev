from fastapi import Header,Body
from apps.api.pcm_5b2 import create_pcm_app as previous
from packages.application.service import reject,fields
from packages.extraction.service import extract

def create_pcm_app(service,embedder=None,llm=None):
    app=previous(service,embedder);app.title='REKOA G5c1 — DEMO';app.version='0.6.3'
    @app.post('/ai/incidents/{iid}/extraction-preview')
    def preview(iid:str,body:dict=Body(...),authorization:str|None=Header(None)):
        if not authorization or not authorization.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        fields(body,('expected_revision',))
        return extract(service,authorization[7:],iid,body['expected_revision'],llm)
    return app
