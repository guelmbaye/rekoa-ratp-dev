"""UI adapter contract + real HTTP application paths (not browser acceptance)."""
import unittest
from html.parser import HTMLParser
from pathlib import Path
from collections import Counter
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed,PathRunner
from apps.api.pcm_7a import create_pcm_app,STATIC
from apps.api.pcm_6b2f import create_pcm_app as previous
from packages.application.technical_memory_diff import seed_publication

class Markup(HTMLParser):
    def __init__(self,text):
        super().__init__();self.ids=[];self.assets=[];self.inline=[];self.feed(text)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag in ('script','link','img'):self.assets.append(a.get('src',a.get('href','')))
        if any(k.startswith('on') or k=='style' for k in a):self.inline.append(tag)

class Presentation(unittest.TestCase):
    def test_static_ids(self):
        old=Markup((STATIC.parent/'pcm_6b2f/index.html').read_text(encoding='utf-8'));new=Markup((STATIC/'index.html').read_text(encoding='utf-8'))
        self.assertEqual(Counter(old.ids),Counter(new.ids));self.assertEqual(len(new.ids),len(set(new.ids)))
    def test_no_remote_or_inline_assets(self):
        new=Markup((STATIC/'index.html').read_text(encoding='utf-8'));self.assertEqual(new.assets,['/pcm.css','/pcm.js']);self.assertFalse(new.inline)
    def test_same_commands(self):
        old=(STATIC.parent/'pcm_6b2f/pcm.js').read_text(encoding='utf-8');new=(STATIC/'pcm.js').read_text(encoding='utf-8')
        # All network-call lines (outside dashboard) must be identical except navigation init.
        lines=lambda s:[x for x in s.splitlines() if 'await api(' in x and "$('loginform').addEventListener" not in x]
        self.assertEqual(lines(old),lines(new))
    def test_no_new_network_calls(self):
        old=(STATIC.parent/'pcm_6b2f/pcm.js').read_text(encoding='utf-8');new=(STATIC/'pcm.js').read_text(encoding='utf-8')
        for x in ('fetch(', 'XMLHttpRequest','WebSocket','localStorage','sessionStorage','sendBeacon','innerHTML'):
            self.assertEqual(old.count(x),new.count(x),x)
    def test_ux_contract(self):
        h=(STATIC/'index.html').read_text(encoding='utf-8');j=(STATIC/'pcm.js').read_text(encoding='utf-8');c=(STATIC/'pcm.css').read_text(encoding='utf-8');self.assertIn('MODE DÉMONSTRATION',h);self.assertIn('create-panel',h);self.assertIn("switchPage('home');await list();notify('Session ouverte.');",j);self.assertIn('profile-totals',j);self.assertIn('minmax(0,1fr)',c)

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cm=demo();cls.s,cls.t=cls.cm.__enter__();cls.addClassCleanup(cls.cm.__exit__,None,None,None);cls.app=create_pcm_app(cls.s);seed_publication(cls.app.state.information,cls.t);cls.token=seed(cls.s,cls.app,cls.t);cls.c=TestClient(cls.app);cls.addClassCleanup(cls.c.close)
    def test_nonstatic_routes_identical(self):
        old=previous(self.s);routes=lambda app:sorted((r.path,tuple(sorted(r.methods or []))) for r in app.routes if r.path not in ('/','/pcm.js','/pcm.css'));self.assertEqual(routes(old),routes(self.app));self.assertEqual(old.openapi(),self.app.openapi())
    def test_static_headers(self):
        for url,file in [('/','index.html'),('/pcm.js','pcm.js'),('/pcm.css','pcm.css')]:
            r=self.c.get(url);self.assertEqual(r.status_code,200);self.assertEqual(r.content,(STATIC/file).read_bytes());self.assertIn("connect-src 'self'",r.headers['content-security-policy']);self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy']);self.assertEqual(r.headers['cache-control'],'no-store')
    def test_auth(self):
        for url in ('/pcm/session','/workspace/incidents','/maintenance/incidents/LAB-01/technical-memory?revision=0'):
            self.assertEqual(self.c.get(url).status_code,401)
    def test_dashboard_data(self):
        r=self.c.get('/workspace/incidents',headers={'Authorization':'Bearer '+self.token});self.assertEqual(r.status_code,200);self.assertEqual({x['incident_id'] for x in r.json()['incidents']},{'LAB-01','LAB-02','LAB-03','LAB-PAST'})
    def test_nominal_path_and_refusal(self):
        p=PathRunner(self.c,self.token,'LAB-01');p.qualify();p.obs('C1');p.check();p.guide();p.cmd('outcomes',409,decision_id=p.decision);p.outcome();self.assertEqual(p.read()['state'],'RESOLVED_VERIFIED')
    def test_technical_preview_no_authority(self):
        p=PathRunner(self.c,self.token,'LAB-02');before=p.read();r=p.call('/maintenance/incidents/LAB-02/technical-review',{'revision':0,'family':'ELEVATOR','observations':[]});self.assertFalse(r['operational_authorization']);self.assertEqual(before,p.read())
