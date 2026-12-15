"""Two independent browser contexts, local fixture transport, no live deployment claim."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from apps.api.demo_9b import DemoGateway

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g9b');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];external=[];base='http://localhost:8765'
    try:
        app=DemoGateway(count=2);inv=app.take_invitations()
        with TestClient(app) as c,sync_playwright() as pw:
            opts={'headless':True,'args':['--no-sandbox','--no-proxy-server']}
            if a.browser_path:opts['executable_path']=a.browser_path
            b=pw.chromium.launch(**opts)
            def route(r):
                req=r.request
                if not req.url.startswith(base+'/'):external.append(req.url);r.abort();return
                res=c.request(req.method,req.url[len(base):],headers={k:v for k,v in req.headers.items() if k.lower() not in ('host','content-length','accept-encoding')},content=req.post_data_buffer)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k.lower() not in ('content-length','content-encoding','transfer-encoding')},body=res.content)
            def open_page(code):
                ctx=b.new_context(viewport={'width':1366,'height':768});ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/');page.locator('#token').fill(code);page.get_by_role('button',name='Ouvrir la session').click();expect(page.locator('#app')).to_be_visible(timeout=30000);idle(page);return page
            def idle(page):expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=30000)
            a1=open_page(inv[0]);b1=open_page(inv[1]);checks.append('two_independent_invitation_sessions')
            a1.locator('#navdesk').click();idle(a1);a1.locator('details.create-panel > summary').click();a1.locator('#iid').fill('BROWSER-ONLY-A');a1.locator('#report').fill('Scénario fictif de recette');a1.locator('#create button').click();idle(a1);expect(a1.locator('#caseid')).to_have_text('BROWSER-ONLY-A');checks.append('a_created_case')
            b1.locator('#refresh').click();idle(b1);expect(b1.locator('#homecases')).not_to_contain_text('BROWSER-ONLY-A');checks.append('b_cannot_see_a_case')
            a1.once('dialog',lambda d:d.accept('2'));a1.locator('#demo-reset').click();idle(a1);expect(a1.locator('#homecases')).to_contain_text('LAB-ESC-01',timeout=30000);expect(a1.locator('#homecases')).not_to_contain_text('BROWSER-ONLY-A');checks.append('reset_and_switch_scenario')
            b1.locator('#refresh').click();idle(b1);expect(b1.locator('#homecases')).to_contain_text('LAB-01');expect(b1.locator('#homecases')).not_to_contain_text('LAB-ESC-01');checks.append('other_visitor_unaffected')
            a1.set_viewport_size({'width':390,'height':844});assert a1.evaluate('document.documentElement.scrollWidth <= window.innerWidth');checks.append('mobile_width')
            a1.locator('#logout').click();expect(a1.locator('#login')).to_be_visible();expect(a1.locator('#app')).to_be_hidden();expect(a1.locator('#demo-reset')).to_be_hidden();checks.append('logout_cleanup')
            assert not errors and not external;checks.append('no_js_errors_or_external_requests');b.close()
        r={'status':'PASS_BROWSER_G9B_ASGI_FIXTURE','checks':checks,'fixture_only':True,'industrial_validation':False}
    except Exception as e:r={'status':'FAIL_OR_BLOCKED_BROWSER_G9B','checks':checks,'error':str(e)[:1600],'fixture_only':True,'industrial_validation':False}
    (out/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
