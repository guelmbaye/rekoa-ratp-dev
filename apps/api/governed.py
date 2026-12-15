"""Supported G3b1 entrypoint; original G3a factory is a regression fixture."""
from pathlib import Path
import os
from fastapi import Header, Body
from apps.api.main import create_app
from packages.application.knowledge import GovernedService
from packages.application.service import Rejection
from packages.adapters.store import Database

def create_governed_app(service):
    app=create_app(service); app.title='REKOA G3b1 — SYNTHETIC ONLY'; app.version='0.4.1'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None)!='/health/ready']
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '): raise Rejection(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/health/ready')
    def ready():
        with service.db.transaction() as c: service.knowledge.manifest(c)
        return {'status':'READY','synthetic_only':True,'backend':'postgres' if service.db.postgres else 'sqlite-test'}
    @app.get('/knowledge')
    def review(authorization:str|None=Header(None)): return service.knowledge.review(bearer(authorization))
    @app.get('/knowledge/{vid}')
    def review_version(vid:str,authorization:str|None=Header(None)): return service.knowledge.review(bearer(authorization),vid)
    @app.post('/knowledge/{vid}/{action}')
    def change(vid:str,action:str,body:dict=Body(...),authorization:str|None=Header(None)): return service.knowledge.action(bearer(authorization),vid,action,body)
    @app.get('/documents')
    def search(q:str='',authorization:str|None=Header(None)): return service.documents(bearer(authorization),q)
    @app.get('/documents/{vid}')
    def document(vid:str,authorization:str|None=Header(None)): return service.documents(bearer(authorization),version_id=vid)
    return app

def from_env():
    dsn=os.environ.get('REKOA_DATABASE_URL')
    if not dsn: raise RuntimeError('REKOA_DATABASE_URL required')
    db=Database(dsn,postgres=True,schema=os.environ.get('REKOA_DB_SCHEMA','public'))
    return create_governed_app(GovernedService(db,Path(__file__).resolve().parents[2]))
