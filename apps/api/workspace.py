"""Supported G3b2 API. Prior factories are regression fixtures only."""
import os
from pathlib import Path
from fastapi import Header, Body
from apps.api.governed import create_governed_app
from packages.application.workspace import WorkspaceService
from packages.application.service import reject
from packages.adapters.store import Database

def create_workspace_app(service):
    app=create_governed_app(service); app.title='REKOA G3b2 — SYNTHETIC ONLY'; app.version='0.4.2'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None)!='/health/ready']
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '): reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/health/ready')
    def ready():
        with service.db.transaction() as c: service.knowledge.manifest(c); service.audit_head(c); service.q(c,'SELECT COUNT(*) FROM incident_access').fetchone()
        return {'status':'READY','synthetic_only':True,'backend':'postgres' if service.db.postgres else 'sqlite-test'}
    @app.get('/workspace/incidents')
    def incidents(authorization:str|None=Header(None)): return service.list_incidents(bearer(authorization))
    @app.get('/workspace/incidents/{iid}')
    def summary(iid:str,authorization:str|None=Header(None)): return service.incident_summary(bearer(authorization),iid)
    @app.get('/workspace/incidents/{iid}/evidence')
    def evidence(iid:str,authorization:str|None=Header(None)): return service.evidence_view(bearer(authorization),iid)
    @app.post('/workspace/incidents/{iid}/export')
    def export(iid:str,body:dict=Body(...),authorization:str|None=Header(None)): return service.export(bearer(authorization),iid,body)
    @app.get('/workspace/directory')
    def directory(authorization:str|None=Header(None)): return service.directory(bearer(authorization))
    @app.post('/workspace/incidents/{iid}/transfer-preview')
    def preview(iid:str,body:dict=Body(...),authorization:str|None=Header(None)): return service.preview_transfer(bearer(authorization),iid,body)
    @app.post('/workspace/incidents/{iid}/transfer')
    def transfer(iid:str,body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)): return service.transfer(bearer(authorization),iid,idempotency_key,body)
    return app

def from_env():
    dsn=os.environ.get('REKOA_DATABASE_URL')
    if not dsn: raise RuntimeError('REKOA_DATABASE_URL required')
    db=Database(dsn,postgres=True,schema=os.environ.get('REKOA_DB_SCHEMA','public'))
    return create_workspace_app(WorkspaceService(db,Path(__file__).resolve().parents[2]))
