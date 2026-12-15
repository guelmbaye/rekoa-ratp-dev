import unittest,uuid
from fastapi.testclient import TestClient
from apps.api.demo_9b import DemoGateway

class Sessions(unittest.TestCase):
    def setUp(self):
        self.now=0;self.g=DemoGateway(count=2,ttl=60,invite_ttl=60,clock=lambda:self.now)
        self.inv=self.g.take_invitations();self.c=TestClient(self.g);self.c.__enter__();self.addCleanup(self.c.__exit__,None,None,None)
    def activate(self,i=0,role='elevator'):
        r=self.c.post('/demo/activate',json={'invitation':self.inv[i],'scenario':role});self.assertEqual(r.status_code,201,r.text);return r.json()['token']
    def req(self,t,path,body=None):
        h={'Authorization':'Bearer '+t,'Idempotency-Key':uuid.uuid4().hex}
        return self.c.get(path,headers=h) if body is None else self.c.post(path,headers=h,json=body)
    def test_invitation_one_use(self):
        t=self.activate();self.assertEqual(self.c.post('/demo/activate',json={'invitation':self.inv[0],'scenario':'elevator'}).status_code,401)
        self.assertEqual(self.req(self.inv[0],'/pcm/session').status_code,401);self.assertEqual(self.req(t,'/pcm/session').json()['actor_id'],'AGENT-A')
    def test_isolation_same_role(self):
        a=self.activate();b=self.activate(1);r=self.req(a,'/incidents',{'incident_id':'ONLY-A','report':'Simulation A'});self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(self.req(a,'/incidents/ONLY-A').status_code,200);self.assertIn(self.req(b,'/incidents/ONLY-A').status_code,(403,404))
        self.assertNotIn('ONLY-A',self.req(b,'/workspace/demo-status').text)
        self.assertIn(self.req(b,'/workspace/incidents/ONLY-A/escalation-export',{}).status_code,(400,403,404,422))
    def test_reset_and_role(self):
        a=self.activate();b=self.activate(1);self.assertEqual(self.req(a,'/incidents',{'incident_id':'ONLY-A','report':'Simulation A'}).status_code,201)
        self.assertEqual(self.req(b,'/incidents',{'incident_id':'ONLY-B','report':'Simulation B'}).status_code,201)
        r=self.req(a,'/demo/reset',{'scenario':'escalator'});self.assertEqual(r.status_code,200,r.text);new=r.json()['token'];self.assertNotEqual(new,a)
        self.assertEqual(self.req(a,'/pcm/session').status_code,401);self.assertEqual(self.req(new,'/pcm/session').json()['actor_id'],'AGENT-B')
        self.assertIn(self.req(new,'/incidents/ONLY-A').status_code,(403,404));self.assertEqual(self.req(b,'/incidents/ONLY-B').status_code,200)
    def test_expiry_and_logout(self):
        a=self.activate();b=self.activate(1);self.assertEqual(self.req(a,'/demo/logout',{}).status_code,200);self.assertEqual(self.req(a,'/pcm/session').status_code,401)
        self.now=61;self.assertEqual(self.req(b,'/pcm/session').status_code,401);self.assertFalse(self.g.sessions)
    def test_invalid_and_bounds(self):
        self.assertEqual(self.c.get('/workspace/demo-status').status_code,401);self.assertEqual(self.c.post('/demo/activate',json={'invitation':self.inv[0],'scenario':[]}).status_code,400)
        self.assertEqual(self.c.post('/demo/activate',content=b'x'*65537).status_code,413);self.now=61;self.assertEqual(self.c.post('/demo/activate',json={'invitation':self.inv[0],'scenario':'elevator'}).status_code,401)
    def test_static_and_headers(self):
        r=self.c.get('/');self.assertEqual(r.status_code,200);self.assertIn('Code d’invitation',r.text);self.assertEqual(r.headers['cache-control'],'no-store');self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy']);self.assertEqual(self.c.get('/manifest.json').status_code,401)
    def test_busy_refusal(self):
        a=self.activate();self.g.ai_busy=True;self.assertEqual(self.req(a,'/ai/retrieval?q=test').status_code,429);self.g.ai_busy=False
        s=next(iter(self.g.sessions.values()));s.busy=True;self.assertEqual(self.req(a,'/demo/reset',{'scenario':'elevator'}).status_code,429);s.busy=False
    def test_simultaneous_invitation_replay(self):
        from concurrent.futures import ThreadPoolExecutor
        def attempt():return self.c.post('/demo/activate',json={'invitation':self.inv[0],'scenario':'elevator'}).status_code
        with ThreadPoolExecutor(2) as pool:result=list(pool.map(lambda _:attempt(),range(2)))
        self.assertEqual(sorted(result),[201,401]);self.assertEqual(len(self.g.sessions),1)
    def test_reset_invalidates_old_decision(self):
        from tools.maintenance_g6b2b import PathRunner
        a=self.activate();q=PathRunner(self.c,a,'LAB-01');q.qualify();q.obs('C1');q.check();old=q.evaluate('APPLICABLE');r=self.req(a,'/demo/reset',{'scenario':'elevator'});self.assertEqual(r.status_code,200,r.text);new=r.json()['token'];self.assertEqual(self.req(a,'/incidents/LAB-01/accept',{'expected_revision':q.rev,'decision_id':old['decision_id']}).status_code,401)
        p=PathRunner(self.c,new,'LAB-01');p.qualify();p.obs('C1');p.check();fresh=p.evaluate('APPLICABLE');self.assertNotEqual(old['decision_id'],fresh['decision_id']);self.assertEqual(p.cmd('accept',409,decision_id=old['decision_id'])['code'],'STALE_DECISION')
