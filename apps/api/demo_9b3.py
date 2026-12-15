"""G9b3 cookie gateway; open or invitation mode, private rehearsal until deployment audit. Separate SQLite per visitor."""
import hashlib, json, re, secrets, time, hmac
from urllib.parse import urlsplit
from dataclasses import dataclass
from collections import deque
from ipaddress import ip_address
import anyio
from starlette.requests import Request
from starlette.responses import JSONResponse, FileResponse, HTMLResponse
from apps.api.pcm_9a import create_pcm_app, ROOT
from tools.demo_g8g import demo
from tools.release_g9a import seed_unified, seed_escalator

STATIC=ROOT/'apps/pcm_9b3'
COOKIE='rekoa_demo'
MAX_ENVIRONMENTS=8
MAX_BODY=65536
ROLES={'elevator':'AGENT-A','escalator':'AGENT-B'}
ENTRIES={'maintenance':('elevator','LAB-01'),'ai':('elevator','LAB-AI-01'),'escalation':('escalator','LAB-ESC-01')}
OPEN_WINDOW=60
OPEN_GLOBAL_LIMIT=12
OPEN_PEER_LIMIT=4
LLM_LIMIT=20
AI_LIMIT=60
def digest(value):return hashlib.sha256(value.encode('utf-8')).hexdigest()
def credential():return secrets.token_urlsafe(32)

def requires_ai_slot(method,path):
    # Fail closed for new /ai routes; only the two audited non-inference routes
    # (review.history and review.commit) are exempt from the global model slot.
    if not path.startswith('/ai/'):return False
    if method=='GET' and re.fullmatch(r'/ai/incidents/[^/]+/reviews',path):return False
    if method=='POST' and re.fullmatch(r'/ai/incidents/[^/]+/review',path):return False
    return True

@dataclass
class Session:
    context:object
    app:object
    internal:str
    deadline:float
    role:str
    resets:int=0
    calls:int=0
    busy:bool=False
    admin_id:str=""
    revoked:bool=False
    llm_calls:int=0
    ai_calls:int=0

def build(history,embedder,llm,role,deadline):
    cm=demo();s,t=cm.__enter__()
    try:
        app=create_pcm_app(s,history,embedder,llm)
        a=seed_unified(s,app,t);b=seed_escalator(s,app)
        s.revoke('AGENT-B' if role=='elevator' else 'AGENT-A')
        return Session(cm,app,a if role=='elevator' else b,deadline,role)
    except BaseException:
        cm.__exit__(None,None,None);raise

class DemoGateway:
    def __init__(self,history=None,embedder=None,llm=None,*,count=2,ttl=3600,invite_ttl=3600,clock=time.monotonic,origin="http://127.0.0.1:8765",access="invitation"):
        if access not in ("open","invitation") or not (0 if access=="open" else 1)<=count<=8 or not 60<=ttl<=28800 or not 60<=invite_ttl<=86400:raise ValueError('INVALID_DEMO_LIMITS')
        self.access=access;self.open_attempts=deque()
        self.history=history;self.embedder=embedder;self.llm=llm;self.clock=clock;self.ttl=ttl
        u=urlsplit(origin)
        if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.path or u.query or u.fragment or (u.scheme=='http' and u.hostname!='127.0.0.1') or origin!=f'{u.scheme}://{u.netloc}':raise ValueError('INVALID_ORIGIN')
        self.origin=origin;self.host=u.netloc;self.secure_cookie=u.scheme=='https'
        self.sessions={};self.invites={};self.invite_ids={};self._issued=[];self.active=0;self.ai_busy=False;self.pending=0
        self.admin_secret=credential();self.admin_digest=digest(self.admin_secret)
        for _ in range(count):self._issued.append(self.issue(invite_ttl))
    def open_rate_allowed(self,scope):
        # Only the actual ASGI peer; forwarded headers are never trusted here.
        # With a reverse proxy this is a shared limit until G9c configures a trusted boundary.
        now=self.clock()
        while self.open_attempts and self.open_attempts[0][0]<=now-OPEN_WINDOW:self.open_attempts.popleft()
        try:peer=str(ip_address((scope.get("client") or ("",0))[0]))
        except ValueError:return False
        if len(self.open_attempts)>=OPEN_GLOBAL_LIMIT or sum(p==peer for _,p in self.open_attempts)>=OPEN_PEER_LIMIT:return False
        self.open_attempts.append((now,peer));return True
    def issue(self,ttl):
        if len(self.sessions)+len(self.invites)+self.pending>=MAX_ENVIRONMENTS:raise ValueError('CAPACITY')
        v=credential();k=digest(v);self.invites[k]=self.clock()+ttl;self.invite_ids[k]=secrets.token_hex(16)
        return {'id':self.invite_ids[k],'code':v}
    def take_admin_secret(self):
        v=self.admin_secret;self.admin_secret=None;return v
    def admin_list(self):
        now=self.clock()
        return {'invitations':[{'id':self.invite_ids[k],'expires_in':max(0,int(d-now))} for k,d in self.invites.items()], 'sessions':[{'id':s.admin_id,'scenario':s.role,'expires_in':max(0,int(s.deadline-now)),'busy':s.busy,'revoked':s.revoked} for s in self.sessions.values()], 'pending':self.pending,'capacity':MAX_ENVIRONMENTS}
    def take_invitations(self):
        result=self._issued;self._issued=[];return result
    def sweep(self):
        now=self.clock()
        for key,deadline in list(self.invites.items()):
            if deadline<=now:del self.invites[key];self.invite_ids.pop(key,None)
        for key,s in list(self.sessions.items()):
            if (s.deadline<=now or s.revoked) and not s.busy:
                del self.sessions[key];s.context.__exit__(None,None,None)
    def close(self):
        for s in self.sessions.values():s.context.__exit__(None,None,None)
        self.sessions.clear();self.invites.clear();self.invite_ids.clear();self._issued=[];self.admin_secret=None;self.open_attempts.clear()
    async def __call__(self,scope,receive,send):
        if scope['type']=='lifespan':
            async with anyio.create_task_group() as tg:
                async def reap():
                    while True:
                        await anyio.sleep(15);self.sweep()
                while True:
                    message=await receive()
                    if message['type']=='lifespan.startup':
                        tg.start_soon(reap);await send({'type':'lifespan.startup.complete'})
                    elif message['type']=='lifespan.shutdown':
                        tg.cancel_scope.cancel();break
            self.close();await send({'type':'lifespan.shutdown.complete'});return
        if scope['type']!='http':
            if scope['type']=='websocket':await send({'type':'websocket.close','code':1008})
            return
        # For admitted requests, keep the response completion behind the
        # admission cleanup. A real HTTP client can issue its next request as
        # soon as the prior response is complete, before ASGI returns.
        deferred=False;pending_response=[]
        async def secure(message):
            if message['type']=='http.response.start':
                hdr={k.lower():v for k,v in message.get('headers',[])}
                hdr.update({b'cache-control':b'no-store',b'pragma':b'no-cache',b'x-content-type-options':b'nosniff',b'referrer-policy':b'no-referrer',b'x-frame-options':b'DENY',b'content-security-policy':b"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"})
                message={**message,'headers':list(hdr.items())}
            if deferred and message['type'] in ('http.response.start','http.response.body'):
                # Hold headers for single-body responses; for streaming, keep
                # one body chunk pending so completion cannot precede cleanup.
                if message['type']=='http.response.body' and message.get('more_body',False) and pending_response and pending_response[-1]['type']=='http.response.body':
                    for previous in pending_response:await send(previous)
                    pending_response.clear()
                pending_response.append(message)
            else:await send(message)
        async def respond(code,body,token=None,clear=False,ttl=0):
            response=JSONResponse(body,status_code=code)
            if token is not None:response.set_cookie(COOKIE,token,max_age=max(1,ttl),httponly=True,secure=self.secure_cookie,samesite='strict',path='/')
            elif clear:response.delete_cookie(COOKIE,httponly=True,secure=self.secure_cookie,samesite='strict',path='/')
            await response(scope,receive,secure)
        async def error(code,reason):await respond(code,{'code':reason})
        self.sweep();path=scope['path'];method=scope['method'];req=Request(scope,receive)
        if method=='GET' and path in ('/','/pcm.js','/pcm.css','/brand/logo-dark.svg','/brand/icon-light.svg'):
            if req.headers.getlist('host')!=[self.host]:await error(403,'ORIGIN_DENIED');return
            if path=='/':
                mode='local' if self.llm is not None else 'off'
                response=HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"').replace('data-access="invitation"',f'data-access="{self.access}"'))
            elif path.startswith('/brand/'):response=FileResponse(ROOT/'assets/brand'/path.rsplit('/',1)[1],media_type='image/svg+xml')
            else:response=FileResponse(STATIC/path[1:],media_type='text/javascript' if path.endswith('.js') else 'text/css')
            await response(scope,receive,secure);return
        if method not in ('GET','POST'):await error(405,'METHOD_NOT_ALLOWED');return
        # Admin requires a separate high-entropy credential. Future reverse proxy must deny /admin/*.
        admin=path.startswith('/admin/')
        if admin:
            if (scope.get('client') or ('',0))[0] not in ('127.0.0.1','::1') or req.headers.get('origin') is not None or req.headers.get('cookie') is not None or req.headers.getlist('authorization')==[] or len(req.headers.getlist('authorization'))!=1:
                await error(401,'ADMIN_DENIED');return
            a=req.headers['authorization']
            if len(a)!=50 or not a.startswith('Bearer ') or not hmac.compare_digest(digest(a[7:]),self.admin_digest):await error(401,'ADMIN_DENIED');return
        else:
            if req.headers.getlist('host')!=[self.host] or req.headers.getlist('x-rekoa-demo')!=['1'] or req.headers.get('sec-fetch-site') not in (None,'same-origin') or (method=='POST' and req.headers.getlist('origin')!=[self.origin]) or (method=='GET' and req.headers.get('origin') not in (None,self.origin)):
                await error(403,'ORIGIN_DENIED');return
            if req.headers.getlist('authorization'):await error(401,'COOKIE_REQUIRED');return
        if self.active>=8:await error(429,'DEMO_BUSY');return
        key=None;s=None
        open_activation=path=='/demo/open' and method=='POST'
        activation=(path=='/demo/activate' and method=='POST') or open_activation
        if not admin:
            # Reject duplicate credentials rather than accepting ambiguous cookie parsing.
            headers=req.headers.getlist('cookie');values=[]
            for h in headers:
                for part in h.split(';'):
                    name,sep,v=part.strip().partition('=')
                    if sep and name==COOKIE:values.append(v)
            if len(values)==1 and re.fullmatch(r'[A-Za-z0-9_-]{43}',values[0]):key=digest(values[0]);s=self.sessions.get(key)
            if s is not None and (s.revoked or s.deadline<=self.clock()):s=None
            if path=='/demo/status' and method=='GET':
                await respond(200,{'authenticated':s is not None},clear=s is None);return
            if activation and s is not None:await error(409,'SESSION_ALREADY_OPEN');return
            if open_activation and self.access!='open':await error(403,'OPEN_DEMO_DISABLED');return
            if open_activation and not self.open_rate_allowed(scope):await error(429,'OPEN_RATE_LIMIT');return
        if not activation and not admin:
            if s is None:await respond(401,{'code':'UNAUTHENTICATED'},clear=True);return
            if s.busy:await error(429,'SESSION_BUSY');return
            if s.calls>=2000 and path!='/demo/logout':await error(429,'SESSION_LIMIT');return
        # Reserve before reading any request body; no unbounded queued work.
        self.active+=1;deferred=True
        if s and not activation:s.busy=True;s.calls+=1
        ai=False
        try:
            if method=='POST':
                data=bytearray()
                try:
                    with anyio.fail_after(10):
                        async for chunk in req.stream():
                            if len(data)+len(chunk)>MAX_BODY:await error(413,'BODY_TOO_LARGE');return
                            data.extend(chunk)
                except TimeoutError:await error(408,'BODY_TIMEOUT');return
                raw=bytes(data)
            else:raw=b''
            if s and (s.revoked or s.deadline<=self.clock()):await respond(401,{'code':'UNAUTHENTICATED'},clear=True);return
            if admin:
                if method=='GET' and path=='/admin/status':await respond(200,self.admin_list());return
                if method!='POST':await error(405,'METHOD_NOT_ALLOWED');return
                try:
                    body=json.loads(raw)
                    if type(body) is not dict:raise ValueError()
                except (ValueError,UnicodeError):await error(400,'INVALID_BODY');return
                if path=='/admin/invitations' and set(body)=={'ttl'} and type(body['ttl']) is int and 60<=body['ttl']<=86400:
                    try:v=self.issue(body['ttl'])
                    except ValueError:await error(409,'CAPACITY');return
                    await respond(201,v);return
                if path in ('/admin/revoke-invitation','/admin/revoke-session') and set(body)=={'id'} and type(body['id']) is str:
                    if path.endswith('invitation'):
                        for k,i in list(self.invite_ids.items()):
                            if i==body['id']:
                                self.invites.pop(k,None);self.invite_ids.pop(k,None);await respond(200,{'status':'REVOKED'});return
                    else:
                        for candidate in self.sessions.values():
                            if candidate.admin_id==body['id']:
                                candidate.revoked=True;self.sweep();await respond(200,{'status':'REVOKED'});return
                    await error(404,'UNKNOWN_ADMIN_ID');return
                await error(400,'INVALID_ADMIN_COMMAND');return
            if path.startswith('/demo/'):
                if method!='POST':await error(405,'METHOD_NOT_ALLOWED');return
                try:
                    body=json.loads(raw)
                    if type(body) is not dict:raise ValueError()
                except (ValueError,UnicodeError):await error(400,'INVALID_BODY');return
                if activation:
                    entry=None
                    if open_activation:
                        if set(body)!={'entry'} or type(body['entry']) is not str or body['entry'] not in ENTRIES:
                            await error(400,'INVALID_DEMO_ENTRY');return
                        if len(self.sessions)+len(self.invites)+self.pending>=MAX_ENVIRONMENTS:
                            await error(429,'DEMO_CAPACITY');return
                        role,entry=ENTRIES[body['entry']];admin_id=secrets.token_hex(16)
                    else:
                        if set(body)!={'invitation','scenario'} or type(body['invitation']) is not str or len(body['invitation'])!=43 or type(body['scenario']) is not str or body['scenario'] not in ROLES:
                            await error(400,'INVALID_INVITATION_REQUEST');return
                        ik=digest(body['invitation']);deadline=self.invites.get(ik,0)
                        if deadline<=self.clock():await error(401,'INVALID_OR_EXPIRED_INVITATION');return
                        admin_id=self.invite_ids.pop(ik);del self.invites[ik];role=body['scenario']
                    # Reserve capacity atomically before yielding to the builder.
                    self.pending+=1
                    try:fresh=await anyio.to_thread.run_sync(build,self.history,self.embedder,self.llm,role,self.clock()+self.ttl)
                    finally:self.pending-=1
                    if fresh.deadline<=self.clock():fresh.context.__exit__(None,None,None);await error(401,'SESSION_EXPIRED');return
                    tok=credential();fresh.admin_id=admin_id;self.sessions[digest(tok)]=fresh
                    ttl=max(0,int(fresh.deadline-self.clock()));await respond(201,{'scenario':fresh.role,'expires_in':ttl,**({'entry_case':entry} if entry else {})},token=tok,ttl=ttl);return
                if path=='/demo/logout' and body=={}:
                    del self.sessions[key];s.context.__exit__(None,None,None);await respond(200,{'status':'SESSION_CLOSED'},clear=True);return
                if path=='/demo/reset' and set(body)=={'scenario'} and type(body['scenario']) is str and body['scenario'] in ROLES:
                    if s.resets>=5:await error(429,'RESET_LIMIT');return
                    fresh=await anyio.to_thread.run_sync(build,self.history,self.embedder,self.llm,body['scenario'],s.deadline)
                    if s.revoked or s.deadline<=self.clock():fresh.context.__exit__(None,None,None);await respond(401,{'code':'UNAUTHENTICATED'},clear=True);return
                    fresh.resets=s.resets+1;fresh.calls=s.calls;fresh.llm_calls=s.llm_calls;fresh.ai_calls=s.ai_calls;fresh.admin_id=s.admin_id;del self.sessions[key];s.context.__exit__(None,None,None)
                    tok=credential();self.sessions[digest(tok)]=fresh
                    ttl=max(0,int(fresh.deadline-self.clock()));await respond(200,{'scenario':fresh.role,'expires_in':ttl},token=tok,ttl=ttl);return
                await error(400,'INVALID_DEMO_COMMAND');return
            if requires_ai_slot(method,path):
                if self.ai_busy:await error(429,'AI_BUSY_RETRY_OR_MANUAL');return
                llm_request=method=='POST' and re.fullmatch(r'/ai/incidents/[^/]+/review-preview',path) is not None
                if s.ai_calls>=AI_LIMIT or (llm_request and s.llm_calls>=LLM_LIMIT):await error(429,'AI_SESSION_LIMIT');return
                s.ai_calls+=1
                if llm_request:s.llm_calls+=1
                self.ai_busy=True;ai=True
            # Preserve request semantics but never pass external bearer to the service.
            headers=[(k,v) for k,v in scope['headers'] if k.lower() not in (b'authorization',b'cookie')];headers.append((b'authorization',('Bearer '+s.internal).encode('ascii')))
            child={**scope,'headers':headers};sent=False
            async def replay():
                nonlocal sent
                if not sent:sent=True;return {'type':'http.request','body':raw,'more_body':False}
                return await receive()
            await s.app(child,replay,secure)
        finally:
            if ai:self.ai_busy=False
            if s and not activation:s.busy=False
            self.active-=1
            self.sweep()
            # Child and all state changes have completed before the client
            # can receive the last response bytes. No early unlock during work.
            if pending_response and pending_response[-1]['type']=='http.response.body' and not pending_response[-1].get('more_body',False):
                for message in pending_response:await send(message)

