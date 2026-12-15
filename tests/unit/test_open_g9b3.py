import unittest,uuid,asyncio,httpx
from fastapi.testclient import TestClient
from apps.api.demo_9b3 import DemoGateway, COOKIE, ENTRIES,digest
class OpenDemo(unittest.TestCase):
    def setUp(self):
        self.now=0;self.origin='http://127.0.0.1:8765';self.g=DemoGateway(count=0,access='open',clock=lambda:self.now,origin=self.origin);self.addCleanup(self.g.close);self.h={'X-REKOA-Demo':'1','Origin':self.origin};self.secret=self.g.take_admin_secret()
    def client(self,ip='127.0.0.1',gateway=None,origin=None):
        c=TestClient(gateway or self.g,base_url=origin or self.origin,client=(ip,12345));self.addCleanup(c.close);return c
    def post(self,c,path,body,headers=None):return c.post(path,json=body,headers={**self.h,'Idempotency-Key':uuid.uuid4().hex,**(headers or {})})
    def start(self,c,entry='maintenance'):
        r=self.post(c,'/demo/open',{'entry':entry});self.assertEqual(r.status_code,201,r.text);self.assertEqual(r.json()['entry_case'],ENTRIES[entry][1]);self.assertNotIn('token',r.json());return r
    def test_three_entries(self):
        for entry,(role,iid) in ENTRIES.items():
            c=self.client();r=self.start(c,entry);self.assertIn('HttpOnly',r.headers['set-cookie']);self.assertEqual(r.json()['scenario'],role);self.assertEqual(c.get('/incidents/'+iid,headers=self.h).status_code,200);self.assertEqual(c.get('/pcm/session',headers=self.h).json()['actor_id'],'AGENT-A' if role=='elevator' else 'AGENT-B')
    def test_isolation_reset_revocation(self):
        a,b=self.client(),self.client();self.start(a);self.start(b)
        self.assertEqual(self.post(a,'/incidents',{'incident_id':'OPEN-A','report':'Simulation'}).status_code,201);self.assertIn(b.get('/incidents/OPEN-A',headers=self.h).status_code,(403,404));self.assertTrue(a.get('/demo/status',headers=self.h).json()['authenticated']);old=a.cookies.get(COOKIE);sid=self.g.sessions[digest(old)].admin_id
        self.assertEqual(self.post(a,'/demo/reset',{'scenario':'escalator'}).status_code,200);self.assertNotEqual(a.cookies.get(COOKIE),old);self.assertIn(a.get('/incidents/OPEN-A',headers=self.h).status_code,(403,404));self.assertEqual(b.get('/pcm/session',headers=self.h).status_code,200)
        self.assertEqual(self.client().post('/admin/revoke-session',headers={'Authorization':'Bearer '+self.secret},json={'id':sid}).status_code,200);self.assertEqual(a.get('/pcm/session',headers=self.h).status_code,401);self.assertEqual(b.get('/pcm/session',headers=self.h).status_code,200)
    def test_private_mode(self):
        g=DemoGateway(count=1);self.addCleanup(g.close);c=self.client(gateway=g);self.assertEqual(self.post(c,'/demo/open',{'entry':'ai'}).status_code,403);self.assertIn('data-access="invitation"',c.get('/').text);code=g.take_invitations()[0]['code'];self.assertEqual(self.post(c,'/demo/activate',{'invitation':code,'scenario':'elevator'}).status_code,201)
    def test_input_origin_existing_session(self):
        c=self.client();self.assertEqual(self.post(c,'/demo/open',{'entry':'admin'}).status_code,400);self.assertEqual(self.post(c,'/demo/open',{'entry':'ai','role':'R-B'}).status_code,400);self.assertEqual(self.post(c,'/demo/open',{'entry':'ai'},{'Origin':'https://foreign.example'}).status_code,403);self.start(c);self.assertEqual(self.post(c,'/demo/open',{'entry':'ai'}).status_code,409)
    def test_peer_limit_no_forwarded_trust(self):
        c=self.client()
        for i in range(4):self.assertEqual(self.post(c,'/demo/open',{'entry':'invalid'},{'X-Forwarded-For':f'192.0.2.{i}'}).status_code,400)
        self.assertEqual(self.post(c,'/demo/open',{'entry':'ai'},{'X-Forwarded-For':'192.0.2.99'}).json()['code'],'OPEN_RATE_LIMIT');self.start(self.client('192.0.2.20'));self.now=61;self.start(c)
    def test_global_limit(self):
        for i in range(12):self.assertEqual(self.post(self.client(f'192.0.2.{i+1}'),'/demo/open',{'entry':'bad'}).status_code,400)
        self.assertEqual(self.post(self.client('192.0.2.99'),'/demo/open',{'entry':'ai'}).status_code,429);self.assertEqual(len(self.g.open_attempts),12)
    def test_capacity_atomic(self):
        for _ in range(7):self.g.issue(3600)
        async def go():
            async def one():
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.g,client=('127.0.0.1',1)),base_url=self.origin) as c:return await c.post('/demo/open',headers=self.h,json={'entry':'ai'})
            return await asyncio.gather(one(),one())
        results=asyncio.run(go());self.assertEqual(sorted(r.status_code for r in results),[201,429]);self.assertEqual(len(self.g.sessions),1);self.assertEqual(self.g.pending,0)
    def test_ai_quota_reset(self):
        c=self.client();self.start(c);s=next(iter(self.g.sessions.values()));s.llm_calls=20
        self.assertEqual(self.post(c,'/ai/incidents/LAB-AI-01/review-preview',{'expected_revision':0}).json()['code'],'AI_SESSION_LIMIT');self.assertEqual(c.get('/pcm/session',headers=self.h).status_code,200);self.assertEqual(self.post(c,'/demo/reset',{'scenario':'elevator'}).status_code,200);self.assertEqual(next(iter(self.g.sessions.values())).llm_calls,20);self.assertEqual(self.post(c,'/ai/incidents/LAB-AI-01/review-preview',{'expected_revision':0}).status_code,429)
    def test_secure_cookie_static(self):
        g=DemoGateway(count=0,access='open',origin='https://rekoa.example');self.addCleanup(g.close);c=self.client(gateway=g,origin='https://rekoa.example');r=c.post('/demo/open',json={'entry':'ai'},headers={'Origin':'https://rekoa.example','X-REKOA-Demo':'1'});self.assertEqual(r.status_code,201);self.assertIn('Secure',r.headers['set-cookie']);html=c.get('/');self.assertIn('data-access="open"',html.text)
        for entry in ENTRIES:self.assertIn(f'data-entry="{entry}"',html.text)
        self.assertIn('no-store',html.headers['cache-control'])
