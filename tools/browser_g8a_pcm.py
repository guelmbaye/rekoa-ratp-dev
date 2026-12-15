"""Browser checks, real HTTP loopback and synthetic history fixture only."""
import csv,socket,threading,time,tempfile,argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed
from tools.adaptive_g6b2c import History
from apps.api.pcm_8a import create_pcm_app
from packages.application.technical_memory_diff import seed_publication

def run(out,dsn=None,browser_path=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);checks=[];requests=[];errors=[]
    with tempfile.TemporaryDirectory() as tmp, demo(dsn) as (s,t):
        path=Path(tmp)/'fixture.csv'
        with path.open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f);w.writerow(['row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return']);w.writerow(['1','2026-10-01T12:00:00','added','FIXTURE-EL','2026-10-01','Door problem','false','']);w.writerow(['2','2026-10-01T13:00:00','removed','FIXTURE-EL','2026-10-01','Door problem','false',''])
        app=create_pcm_app(s,History(path));seed_publication(app.state.information,t);token=seed(s,app,t)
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
                def click(i):page.locator('#'+i).click();idle()
                expect(page.locator('#login')).to_be_visible();expect(page.locator('#app')).to_be_hidden();checks.append('login_wall');expect(page.locator('.brand-logo')).to_be_visible();assert page.locator('.brand-logo').evaluate('(el)=>el.complete && el.naturalWidth>0');checks.append('brand_loaded');page.locator('#token').fill(token);page.get_by_role('button',name='Ouvrir la session').click();idle();expect(page.locator('#home')).to_be_visible();expect(page.locator('#metrics .metric')).to_have_count(7);expect(page.locator('#metrics .metric[data-kind=total] strong')).to_have_text('4');expect(page.locator('#metrics .metric[data-kind=RESOLVED_VERIFIED] strong')).to_have_text('1');checks.append('dashboard_counts');page.screenshot(path=str(out/'01_dashboard.png'));page.locator('#homecases .homecase').filter(has_text='LAB-01').get_by_role('button',name='Ouvrir le dossier').click();idle();expect(page.locator('#desk')).to_be_visible();expect(page.locator('#create')).not_to_be_visible();expect(page.locator('#technical-review')).not_to_have_attribute('open','');checks.append('compact_workspace');expect(page.locator('#incident-report')).to_contain_text('EXERCICE FICTIF');checks.append('signalement_above_action');page.screenshot(path=str(out/'02_workspace.png'));expect(page.locator('#adaptive-begin')).to_be_visible();checks.append('initial_question')
                page.locator('#technical-review > summary').click();click('technical-start');expect(page.locator('#technical-value')).to_be_visible();checks.append('published_knowledge_question')
                page.locator('#technical-value').select_option('ABSENT_REPORTED');page.locator('#technical-origin').select_option('OPERATOR_REPORT');page.locator('#technical-reference').fill('Compte rendu de formation : absence explicitement rapportée.');click('technical-add');expect(page.locator('#technical-review')).to_contain_text('anomalie de porte');checks.append('adaptive_question')
                page.get_by_label('Motif de conservation de la synthèse').fill('Conservation de formation');click('technical-save');expect(page.locator('#technical-review')).to_contain_text('Contexte courant');checks.append('explicit_save')
                page.locator('#queue button').filter(has_text='LAB-02').click();idle();page.locator('#queue button').filter(has_text='LAB-01').click();idle();page.locator('#technical-review > summary').click();page.locator('#technical-review details > summary').filter(has_text='Synthèses techniques enregistrées').click();expect(page.locator('#technical-review')).to_contain_text('Contexte courant');checks.append('reopen_saved')
                page.locator('#technical-review').get_by_text('Contexte courant',exact=False).click();page.get_by_role('button',name='Reprendre cette synthèse').click();idle();expect(page.locator('#technical-review')).to_contain_text('anomalie de porte');checks.append('resume_current')
                def report(value):
                    page.locator('#technical-value').select_option(value);page.locator('#technical-origin').select_option('DOCUMENT_REPORT');page.locator('#technical-reference').fill('Compte rendu fictif de formation.');click('technical-add')
                report('PRESENT');expect(page.locator('#technical-review')).to_contain_text('arrêt inattendu')
                report('ABSENT_REPORTED');expect(page.locator('#technical-review')).to_contain_text('écart de niveau')
                report('ABSENT_REPORTED');expect(page.locator('#technical-review')).to_contain_text('Question ciblée')
                report('PRESENT');expect(page.locator('#technical-review')).to_contain_text('défaut d’alignement rapporté — Soutenu');expect(page.locator('.profile-totals')).to_be_visible();checks.append('differentiation_profile')
                page.get_by_label('Motif de conservation de la synthèse').fill('Profil différencié de formation');click('technical-save');checks.append('differentiation_saved')
                page.screenshot(path=str(out/'18_differentiation.png'),full_page=True)
                click('adaptive-begin');page.locator('#technical-review > summary').click();page.locator('#technical-review details > summary').filter(has_text='Synthèses techniques enregistrées').click();expect(page.locator('#technical-review')).to_contain_text('Historique — à réexaminer');expect(page.get_by_role('button',name='Reprendre cette synthèse')).to_have_count(0);checks.append('revision_invalidation')
                page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext');expect(page.locator('#adaptive-report')).to_be_visible();checks.append('g2_qualification_unchanged')
                page.locator('#adaptive-c1').select_option('true');click('adaptive-report');page.get_by_role('button',name='Confirmer C1',exact=True).click();idle();click('evaluate');expect(page.locator('#check')).to_be_visible();page.screenshot(path=str(out/'04_authorized_check.png'));page.locator('#checkval').select_option('true');click('check');click('evaluate');click('accept');click('startguide');click('step');click('requestverification');expect(page.locator('#verify')).to_be_visible();click('verify');expect(page.locator('#notice')).to_contain_text('OUTCOME_NOT_VERIFIED');expect(page.locator('#verify')).to_be_visible();checks.append('unproven_closure_refused');page.locator('#outval').select_option('true');click('outcome');click('verify');expect(page.locator('#summary')).to_contain_text('Résolution vérifiée');expect(page.locator('#progress')).to_contain_text('preuve synthétique');checks.append('verified_training_outcome');page.screenshot(path=str(out/'05_verified.png'))
                for w in (1366,1024,390):page.set_viewport_size({'width':w,'height':768});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'REFLOW'
                checks.append('reflow');page.screenshot(path=str(out/'03_mobile.png'),full_page=True);page.set_viewport_size({'width':1366,'height':768});click('navhome');expect(page.locator('#home')).to_be_visible();expect(page.locator('#metrics .metric[data-kind=total] strong')).to_have_text('4');expect(page.locator('#metrics .metric[data-kind=RESOLVED_VERIFIED] strong')).to_have_text('2');checks.append('dashboard_return');click('logout');expect(page.locator('#technical-context')).to_be_empty();checks.append('logout_cleanup');assert not [r for r in requests if not r.startswith(base+'/')] and not errors,'BROWSER_ERRORS';checks.append('no_external_requests_or_js_errors');b.close()
        finally:server.should_exit=True;thread.join(15);sock.close()
    return {'status':'PASS_BROWSER_G8A_PCM','checks':checks,'checks_passed':len(checks),'backend':'postgres-test' if dsn else 'sqlite-test','external_requests':0,'js_errors':[],'fixture_only':True}

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g8a_pcm');p.add_argument('--browser-path');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    try:r=run(out,browser_path=a.browser_path)
    except Exception as e:
        out.mkdir(parents=True,exist_ok=True);(out/'report.json').write_text(json.dumps({'status':'FAIL_OR_BLOCKED_BROWSER_G8A_PCM','error':str(e)[:2000]},indent=2),encoding='utf-8');raise
    (out/'report.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2))
if __name__=='__main__':main()
