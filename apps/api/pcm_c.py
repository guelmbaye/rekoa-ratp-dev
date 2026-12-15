"""G4a loopback synthetic browser application; no public token provisioning."""
from pathlib import Path
from fastapi import Header
from fastapi.responses import FileResponse
from apps.api.workspace import create_workspace_app
from packages.application.service import reject
from packages.contracts.validation import ContractError
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[2]
STATIC=ROOT/'apps/pcm_c'
def create_pcm_app(service):
    app=create_workspace_app(service); app.title='REKOA G4c — DEMO'; app.version='0.5.2'
    @app.middleware('http')
    async def local_headers(request,call_next):
        response=await call_next(request)
        response.headers['Content-Security-Policy']="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='no-referrer'
        return response
    @app.get('/')
    def home(): return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js(): return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css(): return FileResponse(STATIC/'pcm.css',media_type='text/css')
    def token(auth):
        if not auth or not auth.startswith('Bearer '): reject(401,'UNAUTHENTICATED')
        return auth[7:]
    @app.get('/pcm/session')
    def identity(authorization:str|None=Header(None)):
        with service.db.transaction() as c:
            b=service.bound(c); actor,grants=b.actor(c,token(authorization),'READ')
            return {'actor_id':actor.actor_id,'roles':list(actor.roles),'grants':sorted(grants),'synthetic_only':True}
    @app.get('/pcm/incidents/{iid}/guidance')
    def guidance(iid:str,authorization:str|None=Header(None)):
        with service.db.transaction() as c:
            b=service.bound(c); actor,_=b.actor(c,token(authorization),'GUIDE'); i=b.load(c,iid,actor); s=i.snapshot()
            if s['state'] not in ('PROCEDURE_APPLICABLE','IN_PROGRESS','PENDING_VERIFICATION'): return {'status':'NOT_ACTIVE'}
            try: _,d=i._guide(s['revision'],actor,service.clock(),s['state'])
            except ContractError: return {'status':'STALE_OR_NOT_AUTHORIZED'}
            g=s['guidance']; p=next(p for p in b.engine.corpus['procedures'] if p['version_id']==d['applicable_procedure_version']); crit=next(x for x in b.engine.corpus['outcome_criteria'] if x['criteria_id']==p['outcome_criteria_id'])
            # The current fixture is symbolic. Other procedure paths are not rendered by G4a.
            source=next(x for x in b.engine.corpus['sources'] if x['version_id']==crit['source_ref']['version_id']); raw=(ROOT/source['path']).read_bytes()
            if sha256(raw).hexdigest()!=source['sha256']: reject(503,'KNOWLEDGE_INTEGRITY')
            return {'criteria_text':raw.decode('utf-8'),'criteria_sha256':source['sha256'],'status':'CURRENT','revision':s['revision'],'decision_id':d['decision_id'],'version_id':p['version_id'],'valid_until':d['valid_until'],'steps':g['steps'],'next_step':{'DEMO-P01-v2':'DEMO-STEP-01','DEMO-P01-v3':'DEMO-STEP-03'}.get(p['version_id']) if not g['steps'] else None,'criteria_codes':crit['required_codes'],'criteria_ref':crit['source_ref'],'synthetic_only':True}
    @app.get('/pcm/incidents/{iid}/check/{did}')
    def check_info(iid:str,did:str,authorization:str|None=Header(None)):
        with service.db.transaction() as c:
            b=service.bound(c); actor,_=b.actor(c,token(authorization),'CHECK'); i=b.load(c,iid,actor); rev=i.snapshot()['revision']
            try: _,d=i._authorized(rev,actor,service.clock(),did,'NEED_EVIDENCE')
            except ContractError: reject(409,'STALE_DECISION')
            check=next(x for x in b.engine.corpus['checks'] if x['check_id']==d['next_check_id'])
            return {'check_id':check['check_id'],'observation_codes':check['expected_observation_codes'],'source_ref':check['source_ref'],'revision':rev}
    @app.get('/pcm/incidents/{iid}/escalation-status')
    def escalation_status(iid:str,authorization:str|None=Header(None)):
        # Only an owner with CHECK may see preparation metadata. Transfer itself
        # is still checked atomically by the unchanged workspace service.
        from packages.application.service import Rejection
        with service.db.transaction() as c:
            b=service.bound(c); actor,_=b.actor(c,token(authorization),'CHECK'); i=b.load(c,iid,actor); s=i.snapshot()
            result={'status':'NOT_PREPARED','revision':s['revision']}
            if s['state']!='QUALIFYING' or s['events'][-1]['event_type']!='ESCALATION_PREPARED': return result
            for contact in service.contacts(b,actor):
                try: service.prepared_dossier(b,actor,i,s['revision'],contact['role'])
                except (Rejection,ContractError): continue
                return {'status':'PREPARED','revision':s['revision']}
            return {'status':'STALE_OR_UNAVAILABLE','revision':s['revision']}
    return app
