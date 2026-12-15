"""Browser acceptance of integrated diagnostic, real app via ASGI request interception.
No TCP server is needed; fixture models only, no OS isolation claim.
"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from apps.api.pcm_8e import create_pcm_app
from tools.release_g8e import seed_unified
from tools.demo_g4b import demo
from tools.adaptive_g6b2c import History
from tests.unit.test_extraction import Fixture
from tests.unit.test_hybrid import Fixture as Embedding

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g8e');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];external=[]
    try:
        with demo() as (s,t):
            app=create_pcm_app(s,History(),Embedding(),Fixture());token=seed_unified(s,app,t)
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
                page.locator('#token').fill(token);page.get_by_role('button',name='Ouvrir la session').click();idle();page.locator('#homecases .homecase').filter(has_text='LAB-01').get_by_role('button',name='Ouvrir le dossier').click();idle();click('adaptive-begin');page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext')
                page.get_by_role('button',name='Examiner les symptômes de l’ascenseur (facultatif)').click();expect(page.locator('#focus-technical-inline')).to_be_visible();expect(page.locator('#decision')).to_be_hidden();click('technical-start');expect(page.locator('#focus-technical-inline')).to_contain_text('Question technique ciblée');checks.append('integrated_question_single_surface')
                page.locator('#technical-value').select_option('UNKNOWN');page.locator('#technical-origin').select_option('DOCUMENT_REPORT');page.locator('#technical-reference').fill('Information non établie dans le compte rendu fictif');click('technical-add');expect(page.locator('#focus-technical-inline')).to_contain_text('Situation de sécurité à clarifier');checks.append('unknown_safety_visible');page.locator('#focus-technical-inline .handoff > summary').filter(has_text='Dossier pour le spécialiste (informatif)').click();expect(page.locator('#focus-technical-inline .handoff')).to_contain_text('Journal de défauts — Non établi');checks.append('handoff_visible_without_authority');page.screenshot(path=str(out/'01_safety.png'))
                page.get_by_role('textbox',name='Motif de conservation de la synthèse').fill('Recette alerte enregistrée');click('technical-save');expect(page.locator('#safety-notice')).to_contain_text('Alerte technique enregistrée');checks.append('saved_alert_visible');page.get_by_role('button',name='Revenir à la qualification et à la décision',exact=False).click();expect(page.locator('#safety-notice')).to_be_visible();checks.append('alert_visible_after_return');expect(page.locator('#focus-technical-inline')).to_be_hidden();expect(page.locator('#adaptive-report')).to_be_visible();checks.append('return_to_server_qualification');click('focus-sources');expect(page.locator('#evidence')).to_contain_text('Aucune preuve enregistrée');checks.append('no_g2_evidence_from_analysis');click('focus-work');page.locator('#adaptive-c1').select_option('true');click('adaptive-report');page.locator('#focus-inline .focus-pending').get_by_role('button',name='Confirmer C1').click();idle();click('adaptive-evaluate');expect(page.locator('#check')).to_be_visible();expect(page.locator('#safety-notice')).to_be_visible();checks.append('alert_survives_evaluation');click('focus-context');page.locator('#asset').select_option('DEMO-B');page.locator('#scope').select_option('B');click('confirmcontext');expect(page.get_by_role('button',name='Examiner les symptômes de l’ascenseur (facultatif)')).to_have_count(0);checks.append('context_change_removes_invitation');expect(page.locator('#safety-notice')).to_be_visible();checks.append('historical_alert_survives_context_change');click('focus-context');page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext');page.locator('#adaptive-c1').select_option('true');click('adaptive-report');page.locator('#focus-inline .focus-pending').get_by_role('button',name='Confirmer C1').click();idle();click('adaptive-evaluate');page.locator('#checkval').select_option('true');click('check');click('adaptive-evaluate');click('accept');click('startguide');click('step');click('requestverification');page.locator('#outval').select_option('true');click('outcome');click('verify');expect(page.locator('#progress')).to_contain_text('Aucune remise en service attestée');expect(page.locator('#safety-notice')).to_be_visible();checks.append('alert_survives_documentary_closure');page.screenshot(path=str(out/'02_closed_with_alert.png'));click('logout');expect(page.locator('#safety-notice')).to_be_hidden();expect(page.locator('#safety-notice')).to_be_empty();expect(page.locator('#login')).to_be_visible();expect(page.locator('#technical-context')).to_be_empty();checks.append('logout_cleanup');assert not errors and not external,(errors,external);checks.append('no_js_errors_or_external_requests');b.close()
        r={'status':'PASS_BROWSER_G8E_ASGI_FIXTURE','checks':checks,'fixture_only':True,'transport':'PLAYWRIGHT_ASGI_INTERCEPT','industrial_validation':False}
    except Exception as e:r={'status':'FAIL_OR_BLOCKED_BROWSER_G8E','checks':checks,'error':str(e)[:1800],'fixture_only':True,'industrial_validation':False}
    (out/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n');print(json.dumps(r,indent=2,ensure_ascii=False));return int(not r['status'].startswith('PASS'))
if __name__=='__main__':raise SystemExit(main())
