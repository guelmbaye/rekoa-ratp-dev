"""Browser acceptance of integrated diagnostic, real app via ASGI request interception.
No TCP server is needed; fixture models only, no OS isolation claim.
"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from apps.api.pcm_9a import create_pcm_app
from tools.release_g8g import seed_unified,seed_escalator
from tools.demo_g8g import demo
from tools.adaptive_g6b2c import History
from tests.unit.test_extraction import Fixture
from tests.unit.test_hybrid import Fixture as Embedding

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g9a');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];external=[]
    try:
        with demo() as (s,t):
            app=create_pcm_app(s,History(),Embedding(),Fixture());seed_unified(s,app,t);token=seed_escalator(s,app)
            with TestClient(app) as client,sync_playwright() as pw:
                opts={'headless':True,'args':['--no-sandbox','--no-proxy-server']}
                if a.browser_path:opts['executable_path']=a.browser_path
                b=pw.chromium.launch(**opts);ctx=b.new_context(viewport={'width':1366,'height':768});base='http://localhost:8765'
                def route(r):
                    req=r.request
                    if not req.url.startswith(base+'/'):external.append(req.url);r.abort();return
                    res=client.request(req.method,req.url[len(base):],headers={k:v for k,v in req.headers.items() if k.lower() not in ('host','content-length','accept-encoding')},content=req.post_data_buffer)
                    r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k.lower() not in ('content-length','content-encoding','transfer-encoding')},body=res.content)
                ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/')
                def idle():expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=15000)
                def click(id):page.locator('#'+id).click();idle()
                page.locator('#token').fill(token);page.get_by_role('button',name='Ouvrir la session').click();idle();expect(page.locator('#homecases .homecase').filter(has_text='LAB-ESC-01')).to_contain_text('Aucune alerte enregistrée visible — sécurité non établie');checks.append('dashboard_safety_distinct');page.locator('#homecases .homecase').filter(has_text='LAB-ESC-01').get_by_role('button',name='Ouvrir le dossier').click();idle();click('adaptive-begin');page.locator('#asset').select_option('DEMO-B');page.locator('#scope').select_option('B');click('confirmcontext')
                page.get_by_role('button',name='Examiner les symptômes de l’escalator (facultatif)').click();expect(page.locator('#focus-technical-inline')).to_be_visible();expect(page.locator('#decision')).to_be_hidden();click('technical-start');expect(page.locator('#focus-technical-inline')).to_contain_text('Question technique ciblée');checks.append('integrated_question_single_surface')
                page.locator('#technical-value').select_option('UNKNOWN');page.locator('#technical-origin').select_option('DOCUMENT_REPORT');page.locator('#technical-reference').fill('Information non établie dans le compte rendu fictif');click('technical-add');expect(page.locator('#focus-technical-inline')).to_contain_text('Situation de sécurité à clarifier');checks.append('unknown_safety_visible');page.locator('#focus-technical-inline .handoff > summary').filter(has_text='Dossier pour le spécialiste (informatif)').click();expect(page.locator('#focus-technical-inline .handoff')).to_contain_text('Journal de défauts disponible — Non établi');checks.append('handoff_visible_without_authority');page.screenshot(path=str(out/'01_safety.png'))
                page.get_by_role('textbox',name='Motif de conservation de la synthèse').fill('Recette alerte enregistrée');click('technical-save');expect(page.locator('#safety-notice')).to_contain_text('Alerte technique enregistrée');checks.append('saved_alert_visible');expect(page.locator('#case-status-9a')).to_contain_text('Alerte à réexaminer');expect(page.locator('#case-status-9a')).to_contain_text('Remise en service non attestée');checks.append('case_three_statuses');page.get_by_role('button',name='Revenir à la qualification et à la décision',exact=False).click();idle()
                # No G2 evidence yet. Evaluate, prepare, and preview only via the server.
                click('evaluate');click('prepare');click('preview');expect(page.locator('#escalation-packet')).to_contain_text('Dossier de reprise spécialiste');expect(page.locator('#escalation-packet')).to_contain_text('Analyse technique attribuée');expect(page.locator('#escalation-packet')).to_contain_text('Information non établie dans le compte rendu fictif');expect(page.locator('#escalation-packet')).to_contain_text('Aucune autorisation opérationnelle');checks.append('enriched_packet_attributed_without_authority');page.screenshot(path=str(out/'02_packet.png'))
                with page.expect_download() as dl:click('escalation-export')
                data=json.loads(Path(dl.value.path()).read_text());assert data['data']['format']=='REKOA-DEMO-ESCALATION-v2' and not data['delivery_verified'];checks.append('controlled_local_export');expect(page.locator('#transfer')).to_be_visible();click('transfer');expect(page.locator('#progress')).to_contain_text('Escalade');checks.append('explicit_manual_attestation');click('navhome');expect(page.locator('#homecases')).to_contain_text('Alerte à réexaminer');checks.append('dashboard_alert_after_escalation');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth');checks.append('mobile_width');click('logout');expect(page.locator('#case-status-9a')).to_be_hidden();expect(page.locator('#escalation-packet')).to_have_count(0);expect(page.locator('#login')).to_be_visible();checks.append('logout_cleanup');assert not errors and not external,(errors,external);checks.append('no_js_errors_or_external_requests');b.close()
        r={'status':'PASS_BROWSER_G9A_ASGI_FIXTURE','checks':checks,'fixture_only':True,'transport':'PLAYWRIGHT_ASGI_INTERCEPT','industrial_validation':False}
    except Exception as e:r={'status':'FAIL_OR_BLOCKED_BROWSER_G9A','checks':checks,'error':str(e)[:1800],'fixture_only':True,'industrial_validation':False}
    (out/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2,ensure_ascii=False));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
