import unittest,uuid
from fastapi.testclient import TestClient
from apps.api.demo_9b2 import DemoGateway,COOKIE

class AdminSessions(unittest.TestCase):
    def setUp(self):
        self.now=0;self.origin='http://127.0.0.1:8765';self.g=DemoGateway(count=2,ttl=60,invite_ttl=60,clock=lambda:self.now,origin=self.origin);self.inv=self.g.take_invitations();self.secret=self.g.take_admin_secret();self.a=self.client();self.b=self.client();self.admin=self.client();self.h={'X-REKOA-Demo':'1','Origin':self.origin};self.ah={'Authorization':'Bearer '+self.secret}
    def client(self):
        c=TestClient(self.g,base_url=self.origin,client=('127.0.0.1',12345));self.addCleanup(c.close);return c
    def tearDown(self):self.g.close()
    def activate(self,c,i=0):
        r=c.post('/demo/activate',json={'invitation':self.inv[i]['code'],'scenario':'elevator'},headers=self.h);self.assertEqual(r.status_code,201,r.text);return r
    def post(self,c,path,body):return c.post(path,json=body,headers={**self.h,'Idempotency-Key':uuid.uuid4().hex})
    def status(self):
        r=self.admin.get('/admin/status',headers=self.ah);self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_cookie_refresh_and_no_token_in_body(self):
        r=self.activate(self.a);self.assertNotIn('token',r.json());self.assertIn('HttpOnly',r.headers['set-cookie']);self.assertIn('SameSite=strict',r.headers['set-cookie']);self.assertNotIn('Domain=',r.headers['set-cookie']);self.assertTrue(self.a.get('/demo/status',headers=self.h).json()['authenticated']);self.assertEqual(self.a.get('/pcm/session',headers=self.h).status_code,200);self.assertEqual(self.post(self.a,'/demo/logout',{}).status_code,200);self.assertFalse(self.a.get('/demo/status',headers=self.h).json()['authenticated'])
    def test_cross_origin_and_duplicate_cookie_denied(self):
        self.activate(self.a);before=self.a.cookies.get(COOKIE);self.assertEqual(self.a.post('/demo/reset',json={'scenario':'escalator'},headers={**self.h,'Origin':'https://other.example'}).status_code,403);self.assertEqual(self.a.post('/demo/reset',json={'scenario':'escalator'},headers={'X-REKOA-Demo':'1'}).status_code,403);self.assertEqual(self.a.get('/pcm/session').status_code,403);self.assertEqual(self.a.get('/pcm/session',headers={**self.h,'Cookie':f'{COOKIE}={before}; {COOKIE}={before}'}).status_code,401)
    def test_admin_separation_and_secret_redaction(self):
        self.activate(self.a);self.assertEqual(self.a.get('/admin/status',headers=self.h).status_code,401);self.assertEqual(self.admin.get('/admin/status',headers={'Authorization':'Bearer '+self.inv[1]['code']}).status_code,401);d=self.status();self.assertNotIn(self.secret,str(d));self.assertNotIn(self.inv[1]['code'],str(d));self.assertNotIn(self.a.cookies.get(COOKIE),str(d))
    def test_issue_revoke_invite_and_reuse_capacity(self):
        i=self.inv[0]['id'];r=self.admin.post('/admin/revoke-invitation',headers=self.ah,json={'id':i});self.assertEqual(r.status_code,200);self.assertEqual(self.a.post('/demo/activate',headers=self.h,json={'invitation':self.inv[0]['code'],'scenario':'elevator'}).status_code,401)
        for _ in range(7):self.assertEqual(self.admin.post('/admin/invitations',headers=self.ah,json={'ttl':60}).status_code,201)
        self.assertEqual(self.admin.post('/admin/invitations',headers=self.ah,json={'ttl':60}).status_code,409)
    def test_revoke_one_visitor(self):
        self.activate(self.a);self.activate(self.b,1);sid=self.status()['sessions'][0]['id'];self.assertEqual(sid,self.inv[0]['id']);self.assertEqual(self.post(self.a,'/incidents',{'incident_id':'ONLY-A','report':'Simulation'}).status_code,201);self.assertIn(self.b.get('/incidents/ONLY-A',headers=self.h).status_code,(403,404));self.assertEqual(self.admin.post('/admin/revoke-session',headers=self.ah,json={'id':sid}).status_code,200);self.assertEqual(self.a.get('/pcm/session',headers=self.h).status_code,401);self.assertEqual(self.b.get('/pcm/session',headers=self.h).status_code,200)
    def test_reset_rotates_cookie_and_preserves_admin_id(self):
        self.activate(self.a);old=self.a.cookies.get(COOKIE);sid=self.status()['sessions'][0]['id'];r=self.post(self.a,'/demo/reset',{'scenario':'escalator'});self.assertEqual(r.status_code,200,r.text);self.assertNotIn('token',r.json());self.assertNotEqual(old,self.a.cookies.get(COOKIE));self.assertEqual(self.status()['sessions'][0]['id'],sid);self.assertEqual(self.b.get('/pcm/session',headers={**self.h,'Cookie':COOKIE+'='+old}).status_code,401);self.assertEqual(self.a.get('/pcm/session',headers=self.h).json()['actor_id'],'AGENT-B');self.now=61;self.assertEqual(self.a.get('/pcm/session',headers=self.h).status_code,401)
    def test_busy_revocation_denies_new_calls(self):
        self.activate(self.a);s=next(iter(self.g.sessions.values()));s.busy=True;self.assertEqual(self.admin.post('/admin/revoke-session',headers=self.ah,json={'id':s.admin_id}).status_code,200);self.assertTrue(s.revoked);self.assertEqual(self.a.get('/pcm/session',headers=self.h).status_code,401);s.busy=False;self.g.sweep();self.assertFalse(self.g.sessions)
    def test_secure_cookie_https_profile_and_reject_external_http(self):
        with self.assertRaises(ValueError):DemoGateway(origin='http://example.com')
        g=DemoGateway(origin='https://rekoa.example');self.addCleanup(g.close);inv=g.take_invitations()[0]['code'];c=TestClient(g,base_url='https://rekoa.example');self.addCleanup(c.close);r=c.post('/demo/activate',json={'invitation':inv,'scenario':'elevator'},headers={'X-REKOA-Demo':'1','Origin':'https://rekoa.example'});self.assertEqual(r.status_code,201,r.text);self.assertIn('Secure',r.headers['set-cookie'])
