"""Browser on actual loopback Uvicorn HTTP (not ASGI interception), synthetic data only."""
import argparse,json,socket,sys,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from apps.api.demo_9b2 import DemoGateway
import httpx

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',default='evidence/local/browser_g9b2_http');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];external=[];http_errors=[];inv=[];server=None;thread=None;sock=None
    try:
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM);sock.bind(('127.0.0.1',0));sock.listen(16)
        base='http://127.0.0.1:'+str(sock.getsockname()[1]);app=DemoGateway(count=2,origin=base);inv=[x['code'] for x in app.take_invitations()];secret=app.take_admin_secret();server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,access_log=False,proxy_headers=False,log_level='error'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start();deadline=time.monotonic()+15
        while not server.started and time.monotonic()<deadline:time.sleep(.03)
        assert server.started,'Loopback server unavailable'
        with sync_playwright() as pw:
            opts={'headless':True,'args':['--no-sandbox','--no-proxy-server']}
            if a.browser_path:opts['executable_path']=a.browser_path
            b=pw.chromium.launch(**opts)
            def idle(page):expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=60000)
            def click(page,locator):page.locator(locator).click();idle(page)
            def open_page(code):
                ctx=b.new_context(viewport={'width':1366,'height':768});page=ctx.new_page()
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('request',lambda r:external.append('external request') if not r.url.startswith(base+'/') else None)
                page.on('response',lambda r:http_errors.append({'path':r.url.split('?')[0].removeprefix(base),'status':r.status}) if r.status>=400 else None)
                page.goto(base+'/');idle(page);page.locator('#token').fill(code);page.get_by_role('button',name='Ouvrir la session').click();expect(page.locator('#app')).to_be_visible(timeout=60000);idle(page);return page
            def open_case(page,iid):
                page.locator('#homecases .homecase').filter(has=page.get_by_text(iid,exact=True)).get_by_role('button',name='Ouvrir le dossier').click();idle(page)
                expect(page.locator('#caseid')).to_have_text(iid);expect(page.locator('#focus-case')).to_be_visible();expect(page.locator('#case-status-9a')).to_be_visible()
                expect(page.locator('#notice')).not_to_have_class('error')
            a1=open_page(inv[0]);b1=open_page(inv[1]);checks.append('two_independent_http_sessions')
            open_case(a1,'LAB-01');expect(a1.locator('#adaptive-begin')).to_be_visible();open_case(b1,'LAB-02');expect(b1.locator('#adaptive-begin')).to_be_visible();checks.append('both_existing_cases_opened_without_429')
            click(a1,'#adaptive-begin');expect(a1.locator('#case-status-9a')).to_contain_text('Investigation documentaire');checks.append('qualification_started_over_http')
            click(a1,'#focus-back');a1.locator('details.create-panel > summary').click();a1.locator('#iid').fill('Test ID');a1.locator('#report').fill('Signalement fictif de recette')
            assert not a1.locator('#iid').evaluate('(e)=>e.checkValidity()');a1.locator('#create button').click();idle(a1);expect(a1.locator('#iid')).to_have_value('Test ID');assert not http_errors,http_errors;checks.append('invalid_identifier_blocked_client_side')
            a1.locator('#iid').fill('BROWSER-HTTP-A');assert a1.locator('#iid').evaluate('(e)=>e.checkValidity()');click(a1,'#create button');expect(a1.locator('#caseid')).to_have_text('BROWSER-HTTP-A');expect(a1.locator('#focus-case')).to_be_visible();expect(a1.locator('#adaptive-begin')).to_be_visible();checks.append('valid_identifier_created_and_opened')
            a1.reload();expect(a1.locator('#app')).to_be_visible(timeout=60000);idle(a1);expect(a1.locator('#homecases')).to_contain_text('BROWSER-HTTP-A');assert not a1.evaluate('document.cookie.includes("rekoa_demo=")');checks.append('refresh_preserves_cookie_session');click(b1,'#navhome');expect(b1.locator('#homecases')).not_to_contain_text('BROWSER-HTTP-A');checks.append('other_visitor_cannot_see_created_case')
            a1.once('dialog',lambda d:d.accept('2'));click(a1,'#demo-reset');expect(a1.locator('#homecases')).to_contain_text('LAB-ESC-01');expect(a1.locator('#homecases')).not_to_contain_text('BROWSER-HTTP-A');open_case(a1,'LAB-ESC-01');expect(a1.locator('#adaptive-begin')).to_be_visible();checks.append('reset_switch_and_open_escalator')
            click(b1,'#refresh');expect(b1.locator('#homecases')).to_contain_text('LAB-01');expect(b1.locator('#homecases')).not_to_contain_text('LAB-ESC-01');checks.append('other_visitor_unaffected')
            a1.set_viewport_size({'width':390,'height':844});assert a1.evaluate('document.documentElement.scrollWidth <= window.innerWidth');checks.append('mobile_width')
            click(a1,'#logout');expect(a1.locator('#login')).to_be_visible();expect(a1.locator('#app')).to_be_hidden();click(b1,'#refresh');expect(b1.locator('#homecases')).to_contain_text('LAB-01');checks.append('logout_isolated')
            with httpx.Client(base_url=base,headers={'Authorization':'Bearer '+secret},trust_env=False) as admin:
                rows=admin.get('/admin/status').json()['sessions'];assert len(rows)==1;assert admin.post('/admin/revoke-session',json={'id':rows[0]['id']}).status_code==200
            b1.reload();idle(b1);expect(b1.locator('#login')).to_be_visible();expect(b1.locator('#app')).to_be_hidden();checks.append('admin_revocation_after_reload')
            assert not errors and not external and not http_errors,(errors,external,http_errors);checks.append('no_js_errors_external_requests_or_http_errors');b.close()
        r={'status':'PASS_BROWSER_G9B2_LIVE_HTTP_FIXTURE','checks':checks}
    except Exception as e:
        msg=str(e)
        for v in inv:msg=msg.replace(v,'[REDACTED]')
        if 'secret' in locals():msg=msg.replace(secret,'[REDACTED]')
        r={'status':'FAIL_OR_BLOCKED_BROWSER_G9B2_LIVE_HTTP','checks':checks,'error':msg[:1800]}
    finally:
        if server:server.should_exit=True
        if thread:thread.join(15)
        if sock:sock.close()
    r.update(transport='PLAYWRIGHT_UVICORN_LOOPBACK_HTTP',fixture_only=True,real_model_inference_executed=False,industrial_validation=False,http_errors=http_errors)
    (out/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
