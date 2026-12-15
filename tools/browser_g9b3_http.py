"""Real loopback HTTP browser checks for the three open-demo entrypoints; fixture models only."""
import argparse,json,socket,sys,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from apps.api.demo_9b3 import DemoGateway

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',default='evidence/local/browser_g9b3_http');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];external=[];http_errors=[];server=thread=sock=None
    try:
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(16);base='http://127.0.0.1:'+str(sock.getsockname()[1]);app=DemoGateway(count=0,access='open',origin=base);app.take_admin_secret()
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,proxy_headers=False,log_level='error'));thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start();end=time.monotonic()+15
        while not server.started and time.monotonic()<end:time.sleep(.03)
        assert server.started
        with sync_playwright() as pw:
            opts={'headless':True,'args':['--no-sandbox','--no-proxy-server']}
            if a.browser_path:opts['executable_path']=a.browser_path
            browser=pw.chromium.launch(**opts)
            def idle(pg):expect(pg.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=60000)
            def click(pg,sel):pg.locator(sel).click();idle(pg)
            def open_entry(entry,iid,mobile=False):
                ctx=browser.new_context(viewport={'width':390 if mobile else 1366,'height':844});pg=ctx.new_page();pg.on('pageerror',lambda e:errors.append('page_error'));pg.on('request',lambda r:external.append('external') if not r.url.startswith(base+'/') else None);pg.on('response',lambda r:http_errors.append({'path':r.url.split('?')[0].removeprefix(base),'status':r.status}) if r.status>=400 else None)
                pg.goto(base+'/');idle(pg);expect(pg.locator('#open-demo')).to_be_visible();expect(pg.locator('#invite-demo')).to_be_hidden();expect(pg.locator('[data-entry]')).to_have_count(3)
                if mobile:assert pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                pg.locator('[data-entry="'+entry+'"]').click();expect(pg.locator('#focus-case')).to_be_visible(timeout=60000);idle(pg);expect(pg.locator('#caseid')).to_have_text(iid);expect(pg.locator('#adaptive-begin')).to_be_visible();assert not pg.evaluate('document.cookie.includes("rekoa_demo=")');return pg
            a1=open_entry('maintenance','LAB-01');checks.append('one_click_maintenance')
            b1=open_entry('ai','LAB-AI-01');checks.append('one_click_ai')
            c1=open_entry('escalation','LAB-ESC-01',True);checks.append('one_click_escalation_mobile')
            click(a1,'#focus-back');a1.locator('details.create-panel > summary').click();a1.locator('#iid').fill('OPEN-ONLY-A');a1.locator('#report').fill('Signalement fictif');click(a1,'#create button');expect(a1.locator('#caseid')).to_have_text('OPEN-ONLY-A');expect(a1.locator('#focus-case')).to_be_visible();checks.append('created_in_a')
            click(b1,'#navhome');expect(b1.locator('#homecases')).not_to_contain_text('OPEN-ONLY-A');checks.append('other_visitor_isolated')
            a1.reload();expect(a1.locator('#app')).to_be_visible(timeout=60000);idle(a1);expect(a1.locator('#homecases')).to_contain_text('OPEN-ONLY-A');checks.append('refresh_preserves_session')
            a1.once('dialog',lambda d:d.accept('2'));click(a1,'#demo-reset');expect(a1.locator('#homecases')).to_contain_text('LAB-ESC-01');expect(a1.locator('#homecases')).not_to_contain_text('OPEN-ONLY-A');checks.append('reset_switches_own_scenario')
            click(a1,'#logout');expect(a1.locator('#open-demo')).to_be_visible();expect(a1.locator('#app')).to_be_hidden();click(b1,'#refresh');expect(b1.locator('#homecases')).to_contain_text('LAB-AI-01');checks.append('logout_isolated')
            assert not errors and not external and not http_errors,(errors,external,http_errors);checks.append('no_js_errors_external_requests_or_http_errors');browser.close()
        r={'status':'PASS_BROWSER_G9B3_LIVE_HTTP_FIXTURE','checks':checks}
    except Exception as e:r={'status':'FAIL_OR_BLOCKED_BROWSER_G9B3_LIVE_HTTP','checks':checks,'error':str(e)[:1600]}
    finally:
        if server:server.should_exit=True
        if thread:thread.join(15)
        if sock:sock.close()
    r.update(transport='PLAYWRIGHT_UVICORN_LOOPBACK_HTTP',fixture_only=True,real_model_inference_executed=False,industrial_validation=False,http_errors=http_errors);(out/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
