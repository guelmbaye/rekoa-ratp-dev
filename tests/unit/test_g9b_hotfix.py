"""G9b regressions: actual HTTP transport, bounded admission, manual review during AI."""
import concurrent.futures
import socket
import threading
import time
import unittest
from pathlib import Path
import anyio
import httpx
import uvicorn
from apps.api.demo_9b import DemoGateway, requires_ai_slot

ROOT=Path(__file__).resolve().parents[2]

class LiveHTTP(unittest.TestCase):
    def setUp(self):
        self.g=DemoGateway(count=2);self.inv=self.g.take_invitations()
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM);self.sock.bind(('127.0.0.1',0));self.sock.listen(16)
        self.base='http://127.0.0.1:'+str(self.sock.getsockname()[1]);self.server=uvicorn.Server(uvicorn.Config(self.g,host='127.0.0.1',port=0,log_level='error',access_log=False,proxy_headers=False))
        self.thread=threading.Thread(target=self.server.run,kwargs={'sockets':[self.sock]},daemon=True);self.thread.start();self.addCleanup(self.stop)
        limit=time.monotonic()+10
        while not self.server.started and time.monotonic()<limit:time.sleep(.02)
        self.assertTrue(self.server.started)
        self.c=httpx.Client(base_url=self.base,timeout=30,trust_env=False);self.addCleanup(self.c.close)
    def stop(self):
        self.server.should_exit=True;self.thread.join(10);self.sock.close()
        self.assertFalse(self.thread.is_alive(),'server failed to stop')
    def activate(self,i):
        r=self.c.post('/demo/activate',json={'invitation':self.inv[i],'scenario':'elevator'});self.assertEqual(r.status_code,201,r.text);return {'Authorization':'Bearer '+r.json()['token']}
    def hold(self,headers,path):
        from apps.api.demo_9b import digest
        session=self.g.sessions[digest(headers['Authorization'][7:])];old=session.app;entered=threading.Event();release=threading.Event()
        async def delayed(scope,receive,send):
            if scope['path']==path:
                entered.set()
                with anyio.fail_after(10):
                    while not release.is_set():await anyio.sleep(.01)
            await old(scope,receive,send)
        session.app=delayed;return entered,release
    def test_real_http_overlap_refused_then_sequential_reads_succeed(self):
        a=self.activate(0);b=self.activate(1);path='/maintenance/incidents/LAB-01';q=path+'/qualification';h=path+'/history';query={'revision':0}
        rev=self.c.get('/incidents/LAB-01',headers=a).json()['revision'];query={'revision':rev}
        entered,release=self.hold(a,q)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending=pool.submit(self.c.get,q,headers=a,params=query)
            try:
                self.assertTrue(entered.wait(5));r=self.c.get(h,headers=a,params=query);self.assertEqual((r.status_code,r.json()['code']),(429,'SESSION_BUSY'))
                self.assertEqual(self.c.get('/workspace/demo-status',headers=b).status_code,200)
            finally:release.set()
            self.assertEqual(pending.result(15).status_code,200)
        self.assertEqual(self.c.get(h,headers=a,params=query).status_code,200)
        self.assertEqual(self.c.get(q,headers=a,params=query).status_code,200)
        self.assertEqual(self.c.get(h,headers=a,params=query).status_code,200)
    def test_other_visitor_can_read_review_history_during_ai(self):
        a=self.activate(0);b=self.activate(1);path='/ai/retrieval';entered,release=self.hold(a,path)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending=pool.submit(self.c.get,path,headers=a,params={'q':'fiche'})
            try:
                self.assertTrue(entered.wait(5));r=self.c.get(path,headers=b,params={'q':'fiche'});self.assertEqual((r.status_code,r.json()['code']),(429,'AI_BUSY_RETRY_OR_MANUAL'))
                self.assertEqual(self.c.get('/ai/incidents/LAB-01/reviews',headers=b).status_code,200)
                self.assertEqual(self.c.get('/workspace/demo-status',headers=b).status_code,200)
            finally:release.set()
            self.assertEqual(pending.result(15).status_code,200)
        self.assertEqual(self.c.get(path,headers=b,params={'q':'fiche'}).status_code,200)
    def test_identifier_contract_over_http(self):
        a=self.activate(0);headers={**a,'Idempotency-Key':'invalid-test'}
        r=self.c.post('/incidents',headers=headers,json={'incident_id':'Test ID','report':'Signalement fictif'});self.assertEqual((r.status_code,r.json()['code']),(422,'INVALID_INPUT'))
        r=self.c.post('/incidents',headers={**a,'Idempotency-Key':'valid-test'},json={'incident_id':'TEST-001','report':'Signalement fictif'});self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(self.c.get('/incidents/TEST-001',headers=a).status_code,200)

class StaticContract(unittest.TestCase):
    def test_serialized_qualification_and_history(self):
        s=(ROOT/'apps/pcm_9b/pcm.js').read_text(encoding='utf-8')
        self.assertNotIn('Promise.all',s);self.assertLess(s.index("const q=await api(path+'/qualification?"),s.index("const h=await api(path+'/history?"))
    def test_identifier_help_and_error_labels(self):
        h=(ROOT/'apps/pcm_9b/index.html').read_text(encoding='utf-8');s=(ROOT/'apps/pcm_9b/pcm.js').read_text(encoding='utf-8')
        self.assertIn(r'pattern="[A-Za-z0-9_.:\-]{1,128}"',h);self.assertIn('aria-describedby="iid-help"',h);self.assertIn('TEST-001',h);self.assertIn('SESSION_BUSY:',s);self.assertIn('AI_BUSY_RETRY_OR_MANUAL:',s)
    def test_ai_guard_fail_closed(self):
        for method,path in [('GET','/ai/retrieval'),('POST','/ai/incidents/X/review-preview'),('POST','/ai/incidents/X/extraction-preview'),('GET','/ai/new-route'),('GET','/ai/incidents/X/reviews/'),('POST','/ai/incidents/X/reviews')]:self.assertTrue(requires_ai_slot(method,path))
        for method,path in [('GET','/ai/incidents/X/reviews'),('POST','/ai/incidents/X/review'),('GET','/workspace/demo-status')]:self.assertFalse(requires_ai_slot(method,path))
