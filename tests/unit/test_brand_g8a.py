import unittest,json
from collections import Counter
from html.parser import HTMLParser
from fastapi.testclient import TestClient
from apps.api.pcm_8a import create_pcm_app,create_ai_app,STATIC,BRAND,ROOT,pcm_base,ai_base
from tools.demo_g4b import demo
from tools.seed_g5e4 import seed_information
from tools.rehearse_g8a import run
from tools.adaptive_g6b2c import History
from tools.verify_package import verify
class Markup(HTMLParser):
    def __init__(self,s):super().__init__();self.ids=[];self.assets=[];self.inline=[];self.feed(s)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag in ('script','link','img'):self.assets.append(a.get('src',a.get('href','')))
        if any(k.startswith('on') or k=='style' for k in a):self.inline.append(tag)
class Brand(unittest.TestCase):
    def test_manifest(self):self.assertEqual(verify(ROOT,ROOT/'manifest.json')['status'],'PASS_PACKAGE')
    def test_preserved(self):
        old=json.loads((ROOT/'evidence/upstream/gate7b_manifest.json').read_text());cur={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text())['files']};self.assertEqual(len(old['files']),397);self.assertTrue(all(cur.get(x['path'])==x for x in old['files']))
    def test_static_ids(self):
        for mode,prev in [('pcm','7a'),('ai','5e4')]:
            a=Markup((STATIC[mode]/'index.html').read_text(encoding='utf-8'));b=Markup((ROOT/'apps'/('pcm_'+prev)/'index.html').read_text(encoding='utf-8'));self.assertEqual(Counter(a.ids),Counter(b.ids)+Counter(['incident-report']));self.assertEqual(len(a.ids),len(set(a.ids)));self.assertFalse(a.inline)
    def test_local_assets(self):
        for path in STATIC.values():
            a=Markup((path/'index.html').read_text(encoding='utf-8'));self.assertEqual(set(a.assets),{'/brand/icon-light.svg','/brand/logo-dark.svg','/pcm.css','/pcm.js'});self.assertFalse(a.inline)
        for p in BRAND.glob('*.svg'):self.assertNotRegex(p.read_text(),r'<script|<foreignObject|<image|href=|<text\b')
    def test_network_calls(self):
        for mode,prev in [('pcm','7a'),('ai','5e4')]:
            a=(STATIC[mode]/'pcm.js').read_text(encoding='utf-8');b=(ROOT/'apps'/('pcm_'+prev)/'pcm.js').read_text(encoding='utf-8')
            for x in ('fetch(', 'XMLHttpRequest','WebSocket','localStorage','sessionStorage','sendBeacon','innerHTML','await api(','command('):self.assertEqual(a.count(x),b.count(x),f'{mode} {x}')
    def test_dashboard_and_context(self):
        for mode,path in STATIC.items():
            h=(path/'index.html').read_text(encoding='utf-8');j=(path/'pcm.js').read_text(encoding='utf-8');self.assertIn('case-head',h);self.assertIn('right-rail',h);self.assertIn("switchPage('home');await list();notify('Session ouverte.');",j);self.assertIn('box.append(report)',j);self.assertIn("brandLogout();clear('incident-report')",j)
    def test_pcm_route_contract(self):
        with demo() as (s,t):
            a=pcm_base(s);b=create_pcm_app(s);self.assertEqual(a.openapi(),b.openapi());self.assertEqual({r.path for r in b.routes}-{r.path for r in a.routes},{'/brand/icon-light.svg','/brand/logo-dark.svg'})
    def test_ai_route_contract(self):
        with demo() as (s,t):
            a=ai_base(s);b=create_ai_app(s);self.assertEqual(a.openapi(),b.openapi());self.assertEqual({r.path for r in b.routes}-{r.path for r in a.routes},{'/brand/icon-light.svg','/brand/logo-dark.svg'})
    def test_http_assets_security(self):
        for mode,f in [('pcm',create_pcm_app),('ai',create_ai_app)]:
            with demo() as (s,t),TestClient(f(s)) as c:
                for url in ('/','/pcm.css','/pcm.js','/brand/logo-dark.svg','/brand/icon-light.svg'):
                    r=c.get(url);self.assertEqual(r.status_code,200);self.assertIn("connect-src 'self'",r.headers['content-security-policy']);self.assertEqual(r.headers['cache-control'],'no-store')
                self.assertEqual(c.get('/brand/unknown.svg').status_code,404);self.assertEqual(c.get('/workspace/incidents').status_code,401);self.assertIn('Poste PCM' if mode=='pcm' else 'Atelier IA distinct',c.get('/').text)
    def test_pcm_scenarios(self):self.assertEqual(run(History())['checks_passed'],16)
    def test_ai_existing_routes(self):
        with demo() as (s,t):
            app=create_ai_app(s);seed_information(app.state.information,t);s.create(t['AGENT-A'],'BRAND-TEST-1',{'incident_id':'INC-DEMO-01','report':'La référence est lisible.'})
            with TestClient(app) as c:
                h={'Authorization':'Bearer '+t['AGENT-A']};self.assertEqual(c.get('/pcm/session',headers=h).status_code,200);self.assertEqual(c.get('/workspace/incidents',headers=h).json()['incidents'][0]['incident_id'],'INC-DEMO-01');self.assertTrue(c.get('/ai/retrieval?q=CHK-01',headers=h).json()['hits']);r=c.get('/information/search?q=INFO-REPERE-PCM-v1',headers=h).json();self.assertTrue(r['hits']);self.assertTrue(r['not_authorization'])
