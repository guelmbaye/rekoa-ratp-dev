"""Real browser, real model required for full gate; no test fixture represented as real."""
import socket,threading,time
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright,expect
from tools.demo_g4b import demo
from apps.api.pcm_5e1 import create_pcm_app
from packages.extraction.local_llm import LocalLLM
from tools.http_g5e1 import REPORT

def run(out,dsn=None,llm=None,browser_path=None):
    if type(llm) is not LocalLLM:raise ValueError('Real LLM required')
    out=Path(out);out.mkdir(parents=True,exist_ok=True);checks=[];requests=[];errors=[]
    with demo(dsn) as (s,t):
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];base=f'http://127.0.0.1:{port}';server=uvicorn.Server(uvicorn.Config(create_pcm_app(s,llm=llm),log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            assert server.started
            with sync_playwright() as p:
                opts={'headless':True,'args':['--no-proxy-server']}
                if browser_path:opts['executable_path']=browser_path
                browser=p.chromium.launch(**opts);ctx=browser.new_context(viewport={'width':1366,'height':768});page=ctx.new_page();page.on('request',lambda r:requests.append(r.url));page.on('pageerror',lambda e:errors.append(str(e)));ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());page.goto(base)
                def idle():expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=(llm.timeout+45)*1000)
                def click(id):page.locator('#'+id).click();idle()
                expect(page.locator('#login')).to_be_visible();page.locator('#token').fill(t['AGENT-A']);page.get_by_role('button',name='Ouvrir la session').click();idle();expect(page.locator('#identity')).to_contain_text('AGENT-A');checks.append('session')
                page.locator('#iid').fill('INC-AI-BROWSER');page.locator('#report').fill(REPORT);page.get_by_role('button',name='Créer le dossier').click();idle();click('begin');page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext');expect(page.locator('#ai-analyze')).to_be_visible();checks.append('qualification_context')
                click('ai-analyze');expect(page.locator('#ai-review-result')).to_contain_text('Modèle local exécuté');expect(page.locator('#ai-review-result')).to_contain_text("La référence de l'équipement est lisible.");expect(page.locator('#ai-review-result')).to_contain_text('La fiche de suivi est indisponible.');expect(page.locator('#evidence')).to_contain_text('Aucune preuve enregistrée');checks.append('real_preview_read_only');page.screenshot(path=str(out/'12_natural_preview.png'),full_page=True)
                click('ai-review-submit');expect(page.locator('#notice')).to_contain_text('choix explicite');checks.append('explicit_choices_required')
                for i,action in enumerate(('CONFIRM','REJECT')):
                    page.locator(f'#ai-choice-{i}').select_option(action);page.locator(f'#ai-reason-{i}').fill('Revue humaine synthétique')
                click('ai-review-submit');expect(page.locator('#notice')).to_contain_text('Revue enregistrée');expect(page.locator('#evidence')).to_contain_text('Confirmée par un humain');checks.append('human_review_persisted');expect(page.locator('#evidence')).to_contain_text('Référence historique de l’extraction');assert page.locator('#evidence').get_by_role('button',name='Confirmer C1',exact=True).count()==0;assert page.locator('#evidence').get_by_role('button',name='Confirmer C2',exact=True).count()==0;checks.append('anchors_not_actionable')
                with page.expect_response(lambda r:r.url.endswith('/evaluate') and r.request.method=='POST') as pending:click('evaluate')
                d=pending.value.json();assert d['issue']=='NEED_EVIDENCE' and d['next_check_id']=='CHK-01',d;expect(page.locator('#check')).to_be_visible();page.screenshot(path=str(out/'13_natural_next_check.png'),full_page=True);checks.append('new_deterministic_decision')
                page.locator('#asset').select_option('DEMO-B');expect(page.locator('#ai-analyze')).to_be_disabled();expect(page.locator('#evaluate')).to_be_disabled();assert not page.locator('#check').count();checks.append('unsaved_context_disables_ai')
                for w in (1366,390):
                    page.set_viewport_size({'width':w,'height':768});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),w
                checks.append('reflow');external=[r for r in requests if not r.startswith(base+'/')];assert not external and not errors,(external,errors);checks.append('no_external_requests_or_js_errors');browser.close()
            return {'status':'PASS_BROWSER_G5E1','checks':checks,'checks_passed':len(checks),'backend':'postgres-test' if dsn else 'sqlite-test','external_requests':len(external),'js_errors':errors,'synthetic_only':True}
        finally:server.should_exit=True;thread.join(15);sock.close()
