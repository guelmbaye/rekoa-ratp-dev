import unittest
import httpx
from apps.api.proxy_g9c import ProxyBoundary
from apps.api.demo_9b3 import DemoGateway

class ProxyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.gateway=DemoGateway(count=0,origin='https://rekoa.e-ntsi.com',access='open')
        self.secret=self.gateway.take_admin_secret();self.app=ProxyBoundary(self.gateway,'rekoa.e-ntsi.com',8765)
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app,client=('127.0.0.1',12345)),base_url='https://rekoa.e-ntsi.com')
        self.headers={'X-Real-IP':'192.0.2.1','X-Forwarded-Proto':'https','Origin':'https://rekoa.e-ntsi.com','X-Rekoa-Demo':'1'}
    async def asyncTearDown(self):await self.client.aclose();self.gateway.close()
    async def test_public_host_and_secure_cookie(self):
        r=await self.client.post('/demo/open',headers=self.headers,json={'entry':'maintenance'});self.assertEqual(r.status_code,201);self.assertIn('Secure',r.headers['set-cookie']);self.assertIn('HttpOnly',r.headers['set-cookie'])
        r=await self.client.get('/demo/status',headers=self.headers);self.assertTrue(r.json()['authenticated'])
    async def test_admin_separation(self):
        auth={'Authorization':'Bearer '+self.secret}
        self.assertEqual((await self.client.get('/admin/status',headers={**self.headers,**auth})).status_code,404)
        self.assertEqual((await self.client.get('/admin/status',headers={**auth,'Host':'127.0.0.1:8765'})).status_code,200)
        self.assertEqual((await self.client.get('/admin/status',headers={**auth,'Host':'127.0.0.1:8765','X-Real-IP':'192.0.2.1'})).status_code,404)
    async def test_untrusted_network_peer(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app,client=('192.0.2.5',1)),base_url='https://rekoa.e-ntsi.com') as c:
            self.assertEqual((await c.get('/',headers=self.headers)).status_code,403)
    async def test_invalid_headers(self):
        for headers in ({},{**self.headers,'X-Real-IP':'127.0.0.1'},{**self.headers,'X-Real-IP':'192.0.2.1, 192.0.2.2'},{**self.headers,'X-Forwarded-Proto':'http'},{**self.headers,'Host':'other.example'},{**self.headers,'Authorization':'Bearer anything'}):
            self.assertEqual((await self.client.get('/',headers=headers)).status_code,403)
    async def test_distinct_peer_quota_and_ignore_xff(self):
        for _ in range(4):
            r=await self.client.post('/demo/open',headers={**self.headers,'X-Forwarded-For':'192.0.2.99'},json={'entry':'invalid'});self.assertEqual(r.status_code,400)
        r=await self.client.post('/demo/open',headers={**self.headers,'X-Forwarded-For':'192.0.2.100'},json={'entry':'invalid'});self.assertEqual(r.status_code,429)
        r=await self.client.post('/demo/open',headers={**self.headers,'X-Real-IP':'192.0.2.2'},json={'entry':'invalid'});self.assertEqual(r.status_code,400)
