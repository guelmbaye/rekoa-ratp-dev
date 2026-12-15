"""Synthetic loopback API. Configure persistent database explicitly; no default users."""
from pathlib import Path
from fastapi import FastAPI, Header, Body, HTTPException, Request
from fastapi.responses import JSONResponse
from packages.application.service import Service, Rejection
from packages.contracts.validation import ContractError
from packages.adapters.store import Database
import os

def create_app(service):
    app=FastAPI(title='REKOA G3a — SYNTHETIC ONLY',version='0.4.0',docs_url=None,redoc_url=None,openapi_url=None)
    @app.middleware('http')
    async def no_cache(request,call_next):
        response=await call_next(request); response.headers['Cache-Control']='no-store'; return response
    @app.exception_handler(Rejection)
    async def rejection(request,exc): return JSONResponse({'code':exc.code},status_code=exc.status)
    @app.exception_handler(ContractError)
    async def contract(request,exc):
        s=str(exc); code='STALE_DECISION' if ('STALE' in s or 'UNKNOWN_OR_WRONG_DECISION' in s) else 'CORE_UNAVAILABLE' if ('CORPUS_CHANGED' in s or 'STALE_CORPUS' in s) else 'OUTCOME_NOT_VERIFIED' if 'OUTCOME_NOT_VERIFIED' in s else 'COMMAND_REJECTED'
        return JSONResponse({'code':code},status_code=503 if code=='CORE_UNAVAILABLE' else 409 if code in ('STALE_DECISION','OUTCOME_NOT_VERIFIED') else 422)
    @app.exception_handler(Exception)
    async def unexpected(request,exc): return JSONResponse({'code':'CORE_UNAVAILABLE'},status_code=503)
    def bearer(auth):
        if not auth or not auth.startswith('Bearer '): raise Rejection(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/health/live')
    def live(): return {'status':'LIVE','synthetic_only':True}
    @app.get('/health/ready')
    def ready():
        with service.db.transaction() as c:
            if service.q(c,'SELECT version FROM schema_version').fetchall()!=[(1,)]: raise Rejection(503,'CORE_UNAVAILABLE')
            service.engine.current()
        return {'status':'READY','synthetic_only':True,'backend':'postgres' if service.db.postgres else 'sqlite-test'}
    @app.post('/incidents',status_code=201)
    def create(body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)):
        return service.create(bearer(authorization),idempotency_key,body)
    @app.get('/incidents/{iid}')
    def read(iid:str,authorization:str|None=Header(None)): return service.read(bearer(authorization),iid)
    @app.post('/incidents/{iid}/evaluate')
    def evaluate(iid:str,body:dict=Body(...),authorization:str|None=Header(None)): return service.evaluate(bearer(authorization),iid,body)
    @app.post('/incidents/{iid}/checks/{check_id}/confirm')
    def check(iid:str,check_id:str,body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)):
        if 'check_id' in body: raise Rejection(422,'INVALID_INPUT')
        return service.command(bearer(authorization),iid,'check-confirm',idempotency_key,{**body,'check_id':check_id})
    @app.post('/incidents/{iid}/steps/{step_id}/confirm')
    def step(iid:str,step_id:str,body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)):
        if 'step_id' in body: raise Rejection(422,'INVALID_INPUT')
        return service.command(bearer(authorization),iid,'step-confirm',idempotency_key,{**body,'step_id':step_id})
    @app.post('/incidents/{iid}/{action}')
    def command(iid:str,action:str,body:dict=Body(...),authorization:str|None=Header(None),idempotency_key:str=Header(...)):
        return service.command(bearer(authorization),iid,action,idempotency_key,body)
    return app

def from_env():
    from apps.api.governed import from_env as governed
    return governed()
