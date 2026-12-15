"""G9b invitation gateway, single-process rehearsal only. Separate SQLite per visitor."""
import hashlib, json, re, secrets, time
from dataclasses import dataclass
import anyio
from starlette.requests import Request
from starlette.responses import JSONResponse, FileResponse, HTMLResponse
from apps.api.pcm_9a import create_pcm_app, ROOT
from tools.demo_g8g import demo
from tools.release_g9a import seed_unified, seed_escalator

STATIC=ROOT/'apps/pcm_9b'
MAX_BODY=65536
ROLES={'elevator':'AGENT-A','escalator':'AGENT-B'}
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
    def __init__(self,history=None,embedder=None,llm=None,*,count=2,ttl=3600,invite_ttl=3600,clock=time.monotonic):
        if not 1<=count<=8 or not 60<=ttl<=28800 or not 60<=invite_ttl<=86400:raise ValueError('INVALID_DEMO_LIMITS')
        self.history=history;self.embedder=embedder;self.llm=llm;self.clock=clock;self.ttl=ttl
        self.sessions={};self.invites={};self._issued=[];self.active=0;self.ai_busy=False;self.maintenance=False
        for _ in range(count):
            v=credential();self.invites[digest(v)]=clock()+invite_ttl;self._issued.append(v)
    def take_invitations(self):
        result=self._issued;self._issued=[];return result
    def sweep(self):
        now=self.clock()
        for key,deadline in list(self.invites.items()):
            if deadline<=now:del self.invites[key]
        for key,s in list(self.sessions.items()):
            if s.deadline<=now and not s.busy:
                del self.sessions[key];s.context.__exit__(None,None,None)
    def close(self):
        for s in self.sessions.values():s.context.__exit__(None,None,None)
        self.sessions.clear();self.invites.clear();self._issued=[]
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
        async def secure(message):
            if message['type']=='http.response.start':
                hdr={k.lower():v for k,v in message.get('headers',[])}
                hdr.update({b'cache-control':b'no-store',b'pragma':b'no-cache',b'x-content-type-options':b'nosniff',b'referrer-policy':b'no-referrer',b'x-frame-options':b'DENY',b'content-security-policy':b"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"})
                message={**message,'headers':list(hdr.items())}
            await send(message)
        async def respond(code,body):await JSONResponse(body,status_code=code)(scope,receive,secure)
        async def error(code,reason):await respond(code,{'code':reason})
        self.sweep();path=scope['path'];method=scope['method'];req=Request(scope,receive)
        if method=='GET' and path in ('/','/pcm.js','/pcm.css','/brand/logo-dark.svg','/brand/icon-light.svg'):
            if path=='/':
                mode='local' if self.llm is not None else 'off'
                response=HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"'))
            elif path.startswith('/brand/'):response=FileResponse(ROOT/'assets/brand'/path.rsplit('/',1)[1],media_type='image/svg+xml')
            else:response=FileResponse(STATIC/path[1:],media_type='text/javascript' if path.endswith('.js') else 'text/css')
            await response(scope,receive,secure);return
        if method not in ('GET','POST'):await error(405,'METHOD_NOT_ALLOWED');return
        if self.active>=8:await error(429,'DEMO_BUSY');return
        auth=req.headers.getlist('authorization');key=None;s=None
        activation=path=='/demo/activate' and method=='POST'
        if not activation:
            if len(auth)!=1 or not auth[0].startswith('Bearer ') or len(auth[0])!=50:
                await error(401,'UNAUTHENTICATED');return
            key=digest(auth[0][7:]);s=self.sessions.get(key)
            if s is None or s.deadline<=self.clock():await error(401,'UNAUTHENTICATED');return
            if s.busy:await error(429,'SESSION_BUSY');return
            if s.calls>=2000 and path!='/demo/logout':await error(429,'SESSION_LIMIT');return
        # Reserve before reading any request body; no unbounded queued work.
        self.active+=1
        if s:s.busy=True;s.calls+=1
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
            if path.startswith('/demo/'):
                if method!='POST':await error(405,'METHOD_NOT_ALLOWED');return
                try:
                    body=json.loads(raw)
                    if type(body) is not dict:raise ValueError()
                except (ValueError,UnicodeError):await error(400,'INVALID_BODY');return
                if activation:
                    if set(body)!={'invitation','scenario'} or type(body['invitation']) is not str or len(body['invitation'])!=43 or type(body['scenario']) is not str or body['scenario'] not in ROLES:
                        await error(400,'INVALID_INVITATION_REQUEST');return
                    ik=digest(body['invitation']);deadline=self.invites.get(ik,0)
                    if deadline<=self.clock():await error(401,'INVALID_OR_EXPIRED_INVITATION');return
                    # Consume atomically before yielding. On build failure the invitation stays consumed.
                    del self.invites[ik]
                    fresh=await anyio.to_thread.run_sync(build,self.history,self.embedder,self.llm,body['scenario'],self.clock()+self.ttl)
                    tok=credential();self.sessions[digest(tok)]=fresh
                    await respond(201,{'token':tok,'scenario':fresh.role,'expires_in':max(0,int(fresh.deadline-self.clock()))});return
                if path=='/demo/logout' and body=={}:
                    del self.sessions[key];s.context.__exit__(None,None,None);await respond(200,{'status':'SESSION_CLOSED'});return
                if path=='/demo/reset' and set(body)=={'scenario'} and type(body['scenario']) is str and body['scenario'] in ROLES:
                    if s.resets>=5:await error(429,'RESET_LIMIT');return
                    fresh=await anyio.to_thread.run_sync(build,self.history,self.embedder,self.llm,body['scenario'],s.deadline)
                    fresh.resets=s.resets+1;fresh.calls=s.calls;del self.sessions[key];s.context.__exit__(None,None,None)
                    tok=credential();self.sessions[digest(tok)]=fresh
                    await respond(200,{'token':tok,'scenario':fresh.role,'expires_in':max(0,int(fresh.deadline-self.clock()))});return
                await error(400,'INVALID_DEMO_COMMAND');return
            if requires_ai_slot(method,path):
                if self.ai_busy:await error(429,'AI_BUSY_RETRY_OR_MANUAL');return
                self.ai_busy=True;ai=True
            # Preserve request semantics but never pass external bearer to the service.
            headers=[(k,v) for k,v in scope['headers'] if k.lower()!=b'authorization'];headers.append((b'authorization',('Bearer '+s.internal).encode('ascii')))
            child={**scope,'headers':headers};sent=False
            async def replay():
                nonlocal sent
                if not sent:sent=True;return {'type':'http.request','body':raw,'more_body':False}
                return await receive()
            await s.app(child,replay,secure)
        finally:
            if ai:self.ai_busy=False
            if s:s.busy=False
            self.active-=1
            self.sweep()
