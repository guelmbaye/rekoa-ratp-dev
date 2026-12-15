"""Browser validation of the new information workspace; no model required."""
import socket,threading,time,json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from tools.demo_g4b import demo
from apps.api.pcm_8a import create_ai_app as create_pcm_app
from tools.seed_g5e4 import seed_information,BODY

def run(out,dsn=None,browser_path=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);checks=[];requests=[];errors=[]
    with demo(dsn) as (s,t):
        app=create_pcm_app(s);seed_information(app.state.information,t)
        sock=socket.socket();sock.bind(('127.0.0.1',0));base=f'http://127.0.0.1:{sock.getsockname()[1]}';server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            assert server.started,'SERVER_START'
            with sync_playwright() as p:
                opts={'headless':True,'args':['--no-proxy-server']}
                if browser_path:opts['executable_path']=browser_path
                b=p.chromium.launch(**opts);ctx=b.new_context(viewport={'width':1366,'height':768});ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());page=ctx.new_page();page.on('request',lambda r:requests.append(r.url));page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base)
                def idle():expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=20000)
                def click(id):page.locator('#'+id).click();idle()
                def login(who):page.locator('#token').fill(t[who]);page.get_by_role('button',name='Ouvrir la session').click();idle();expect(page.locator('#identity')).to_contain_text(who)
                def logout():click('logout');expect(page.locator('#login')).to_be_visible();assert not page.locator('#info-results').inner_text() and not page.locator('#info-versions').inner_text();assert page.locator('#info-json').input_value()==''
                def search(q):page.locator('#info-query').fill(q);page.get_by_role('button',name='Rechercher une information').click();idle()
                login('AGENT-A');expect(page.locator('#home')).to_be_visible();expect(page.locator('.brand-logo')).to_be_visible();assert page.locator('.brand-logo').evaluate('(el)=>el.complete && el.naturalWidth>0');checks.append('brand_dashboard');click('navdesk');expect(page.locator('#navgov')).to_be_hidden();page.locator('.create-panel > summary').click();page.locator('#iid').fill('INC-PCM-BROWSER');page.locator('#report').fill('La référence de l’équipement est lisible.');page.get_by_role('button',name='Créer le dossier').click();idle();click('begin');page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext');expect(page.locator('#ai-center #ai-analyze')).to_be_visible();assert page.locator('#context .ai-review').count()==0;checks.append('central_review');click('navdocs');click('kb-information');search('INFO-REPERE-PCM-v1');expect(page.locator('#info-results')).to_contain_text('FORM-SUIVI-A');checks.append('published_information')
                page.screenshot(path=str(out/'14_information.png'),full_page=True);page.get_by_role('button',name='Consulter le document informatif').first.click();idle();expect(page.locator('#info-results')).to_contain_text('Information publiée uniquement');checks.append('full_document')
                click('kb-operational');page.locator('#query').fill('INFO-REPERE-PCM-v1');page.locator('#searchform button').click();idle();expect(page.locator('#documents')).to_contain_text('Aucun passage pertinent');checks.append('namespace_boundary')
                page.locator('#query').fill('CHK-01');page.locator('#searchform button').click();idle();expect(page.locator('#documents')).to_contain_text('DEMO-P01-v2 / S2');checks.append('operational_reference')
                logout();login('AUTHOR-A');click('navgov');click('gov-information');expect(page.locator('#info-import')).to_be_visible();data={**BODY,'document_id':'INFO-BROWSER','title':'Fiche fictive navigateur'};page.locator('#info-json').fill(json.dumps(data,ensure_ascii=False));page.get_by_role('button',name='Importer le brouillon').click();idle();n=page.locator('#info-versions article').filter(has_text='INFO-BROWSER-v1');expect(n).to_contain_text('DRAFT');checks.append('import_draft')
                def action(name):
                    n=page.locator('#info-versions article').filter(has_text='INFO-BROWSER-v1');n.locator('input').fill('Revue fictive explicite');n.get_by_role('button',name=name,exact=True).click();idle()
                action('Soumettre à revue');expect(n).to_contain_text('IN_REVIEW');logout();login('AGENT-A');click('navdocs');click('kb-information');search('INFO-BROWSER-v1');expect(page.locator('#info-results')).to_contain_text('Aucune information');checks.append('unpublished_hidden')
                logout();login('APPROVER-A');click('navgov');click('gov-information');expect(page.locator('#info-import')).to_be_hidden();action('Approuver');expect(n).to_contain_text('APPROVED');logout();login('PUBLISHER-A');click('navgov');click('gov-information');action('Publier');expect(n).to_contain_text('PUBLISHED');n.get_by_role('button',name='Historique de cette version').click();idle();expect(n).to_contain_text('APPROVE · APPROVER-A');checks.append('independent_publication');page.screenshot(path=str(out/'15_governance.png'),full_page=True)
                logout();login('AGENT-A');click('navdocs');click('kb-information');search('INFO-BROWSER-v1');expect(page.locator('#info-results')).to_contain_text('Fiche fictive navigateur');checks.append('published_visible')
                logout();login('PUBLISHER-A');click('navgov');click('gov-information');action('Retirer');expect(n).to_contain_text('WITHDRAWN');logout();login('AGENT-A');click('navdocs');click('kb-information');search('INFO-BROWSER-v1');expect(page.locator('#info-results')).to_contain_text('Aucune information');checks.append('withdrawal')
                for w in (1366,390):page.set_viewport_size({'width':w,'height':768});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'REFLOW'
                checks.append('reflow');logout();checks.append('session_cleanup');external=[r for r in requests if not r.startswith(base+'/')];assert not external and not errors,'BROWSER_ERRORS';checks.append('no_external_requests_or_js_errors');b.close()
        finally:server.should_exit=True;thread.join(15);sock.close()
    return dict(status='PASS_BROWSER_G8A_AI_FIXTURE',checks=checks,checks_passed=len(checks),backend='postgres-test' if dsn else 'sqlite-test',external_requests=0,js_errors=[],synthetic_only=True,no_model_required=True)

if __name__=='__main__':
    import argparse,sys
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g8a_ai');p.add_argument('--browser-path');a=p.parse_args();root=Path(__file__).resolve().parents[1];out=(root/a.out).resolve()
    if not out.is_relative_to(root/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True)
    try:r=run(out,browser_path=a.browser_path)
    except Exception as e:
        (out/'report.json').write_text(json.dumps({'status':'FAIL_OR_BLOCKED_BROWSER_G8A_AI','error':str(e)[:2000]},indent=2),encoding='utf-8');raise
    (out/'report.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))
