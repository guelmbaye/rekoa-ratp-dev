"""Actual HTTP browser acceptance, disposable SQLite fixture; no external network."""
import argparse,json,os,socket,sys,tempfile,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.demo_g4b import demo
from apps.api.pcm_5b2 import create_pcm_app
import uvicorn
from playwright.sync_api import sync_playwright,expect

def run(out,browser_path=None,dsn=None,embedder=None):
    out.mkdir(parents=True,exist_ok=True);checks=[];requests=[];errors=[]
    def passed(name): checks.append(name);print('PASS',name,flush=True)
    with demo(dsn) as (service,tokens):
        app=create_pcm_app(service,embedder)
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];base=f'http://127.0.0.1:{port}'
        server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started,'HTTP server unavailable'
            with sync_playwright() as p:
                kwargs={'headless':True,'args':['--no-proxy-server']};
                if browser_path:kwargs['executable_path']=browser_path
                browser=p.chromium.launch(**kwargs);ctx=browser.new_context(viewport={'width':1366,'height':768},accept_downloads=True)
                page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url));ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base+'/') else route.abort());page.goto(base);expect(page.locator('#login')).to_be_visible();passed('login_wall')
                def login(name):
                    page.locator('#token').fill(tokens[name]);page.get_by_role('button',name='Ouvrir la session').click();expect(page.locator('#notice')).to_have_text('Session ouverte.');expect(page.locator('#identity')).to_contain_text(name)
                def click(id):
                    page.locator('#'+id).click();expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=10000)
                def create(iid):
                    page.locator('#iid').fill(iid);page.locator('#report').fill('Signalement documentaire fictif — DEMO');page.get_by_role('button',name='Créer le dossier').click();expect(page.locator('#caseid')).to_have_text(iid);expect(page.locator('#begin')).to_be_visible();click('begin');expect(page.locator('#confirmcontext')).to_be_visible()
                def context(asset,scope):
                    page.locator('#asset').select_option(asset);page.locator('#scope').select_option(scope);click('confirmcontext')
                def observe(code,val='true'):
                    page.locator('#obscode').select_option(code);page.locator('#obsval').select_option(val);click('propose');b=page.get_by_role('button',name='Confirmer '+code,exact=True);expect(b).to_have_count(1);b.click();expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');expect(page.locator('#evidence')).to_contain_text('CONFIRMED')
                def evaluation(issue):
                    with page.expect_response(lambda r:'/evaluate' in r.url and r.request.method=='POST') as res:click('evaluate')
                    r=res.value;assert r.status==200;rj=r.json();assert rj['issue']==issue,rj;expect(page.locator('#decision')).to_contain_text(issue);return rj
                login('AGENT-A');click('navhome');expect(page.locator('#metrics')).to_contain_text('Dossiers accessibles');expect(page.locator('#homecases')).to_contain_text('Aucun dossier accessible');click('navdirectory');expect(page.locator('#contacts')).to_contain_text('Contact fictif');click('navdesk');passed('dashboard_directory');create('INC-DEMO-ABA');expect(page.locator('#asset')).to_have_value('');expect(page.locator('#scope')).to_have_value('');click('confirmcontext');expect(page.locator('#notice')).to_contain_text('Choisissez explicitement');context('DEMO-A','A');expect(page.locator('#obsval')).to_have_value('');click('propose');expect(page.locator('#notice')).to_contain_text('Choisissez explicitement');passed('explicit_context_and_observation');observe('C1');observe('C2');a=evaluation('APPLICABLE');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Desktop overflow in applicable decision';expect(page.locator('.decision-hero')).to_contain_text('Une procédure est applicable');expect(page.locator('#progress [aria-current=step]')).to_contain_text('Diagnostic');assert not page.locator('#decision details').evaluate('(e)=>e.open');page.locator('#decision details summary').click();expect(page.locator('#decision details')).to_contain_text('G04');page.locator('#decision details summary').click();passed('business_first_technical_disclosure');page.screenshot(path=str(out/'01_applicable.png'),full_page=True);passed('nominal_authorized_source');
                for w,h in [(1366,768),(1024,768),(683,384),(390,844),(320,640)]:
                    page.set_viewport_size({'width':w,'height':h});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),('overflow',w);expect(page.locator('#accept')).to_be_visible();expect(page.locator('#sources')).to_contain_text('DEMO-P01-v2');
                page.set_viewport_size({'width':1366,'height':768});passed('critical_layout_reflow');
                page.route('**/incidents/INC-DEMO-ABA/evaluate',lambda route:route.abort());click('evaluate');expect(page.locator('#notice')).to_contain_text('Traitement suspendu');assert not page.locator('#accept').count() and not page.locator('#propose').count();page.unroute('**/incidents/INC-DEMO-ABA/evaluate');click('refresh');a=evaluation('APPLICABLE');passed('server_unavailable_fail_closed')
                page.locator('#asset').select_option('DEMO-B');expect(page.locator('#evaluate')).to_be_disabled();assert not page.locator('#accept').count();passed('unsaved_context_disables_evaluation');context('DEMO-B','B');assert not page.locator('#accept').count();b=evaluation('ESCALATE');passed('context_mutation_blocks')
                context('DEMO-A','A');ar=evaluation('ESCALATE');assert len({a['decision_id'],b['decision_id'],ar['decision_id']})==3
                # Browser's actual HTTP request reproduces a stale client, without offering such a button in UI.
                r=ctx.request.post(base+'/incidents/INC-DEMO-ABA/accept',headers={'Authorization':'Bearer '+tokens['AGENT-A'],'Idempotency-Key':'STALE-ABA-1'},data={'expected_revision':ar['revision'],'decision_id':a['decision_id']});assert r.status==409 and r.json()['code']=='STALE_DECISION',r.text();passed('real_http_409_stale_decision')
                observe('C1');d=evaluation('NEED_EVIDENCE');assert d['next_check_id']=='CHK-01';expect(page.locator('#sources')).to_contain_text('CHK-01');page.screenshot(path=str(out/'02_next_check.png'),full_page=True);expect(page.locator('#checkval')).to_have_value('');click('check');expect(page.locator('#notice')).to_contain_text('Choisissez explicitement');expect(page.locator('#check')).to_be_visible();passed('explicit_check_result');page.locator('#checkval').select_option('true');click('check');d2=evaluation('APPLICABLE');assert d2['decision_id']!=a['decision_id'];passed('aba_reconfirmation_new_decision')
                click('accept');click('startguide');click('step');click('requestverification');click('verify');expect(page.locator('#notice')).to_contain_text('OUTCOME_NOT_VERIFIED');passed('unproven_outcome_refused');expect(page.locator('#outcome')).to_be_visible();page.locator('#outval').select_option('true');click('outcome');click('verify');expect(page.locator('#summary')).to_contain_text('RESOLVED_VERIFIED');page.screenshot(path=str(out/'03_verified.png'),full_page=True);passed('verified_outcome')
                service.grant('INC-DEMO-ABA','AGENT-A','EXPORT');with_download=page.expect_download();
                with with_download as dl:click('export')
                data=json.loads(Path(dl.value.path()).read_text());from packages.contracts.validation import canonical_digest;assert canonical_digest(data['data'])==data['sha256'];passed('controlled_export')
                create('INC-DEMO-BLOCK');context('DEMO-A','A');observe('C1');observe('C2','false');evaluation('BLOCKED');click('prepare');expect(page.locator('#progress')).to_contain_text('aucune transmission');click('refresh');expect(page.locator('#preview')).to_be_visible();passed('prepared_escalation_resume');click('preview');expect(page.locator('#decision')).to_contain_text('non transmise');page.screenshot(path=str(out/'04_escalation.png'),full_page=True);click('transfer');expect(page.locator('#summary')).to_contain_text('ESCALATED');expect(page.locator('#notice')).to_contain_text('Aucune livraison réelle');passed('blocked_manual_transfer');expect(page.locator('#progress')).to_contain_text('incident non résolu');expect(page.locator('#progress [aria-current=step]')).to_contain_text('Escalade');expect(page.locator('#progress .skipped')).to_have_count(2);page.screenshot(path=str(out/'07_escalated.png'),full_page=True);passed('escalation_not_resolution')
                click('navdocs');expect(page.locator('#documents')).to_contain_text('DEMO-P01-v2');expect(page.locator('#documents')).not_to_contain_text('DEMO-P01-v1');page.locator('#query').fill('CHK-01');page.get_by_role('button',name='Rechercher').click();expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');expect(page.locator('#documents')).to_contain_text('CHK-01');passed('lexical_library');expect(page.locator('#documents')).to_contain_text('DEMO-P01-v2 / S2');expect(page.locator('#documents')).to_contain_text('aucune autorisation');page.locator('#documents details summary').click();expect(page.locator('#documents')).to_contain_text('SHA-256 extrait');page.screenshot(path=str(out/'08_retrieval.png'),full_page=True);passed('exact_citation_and_read_only')
                page.locator('#query').fill('no physical action');page.get_by_role('button',name='Rechercher').click();expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=60000)
                expect(page.locator('#documents')).to_contain_text('Moteur : '+('PostgreSQL FTS + pgvector' if dsn and embedder else 'PostgreSQL FTS' if dsn else 'référence Python'));passed('ranking_backend_verified')
                if embedder is not None:
                    expect(page.locator('#documents')).to_contain_text('Modèle local exécuté',timeout=60000);expect(page.locator('#documents')).to_contain_text('DEMO-P01-v2 / S3');expect(page.locator('#documents')).to_contain_text('sémantique');page.screenshot(path=str(out/'09_semantic.png'),full_page=True);passed('real_model_cross_language_retrieval')
                else:
                    expect(page.locator('#documents')).to_contain_text('Recherche sémantique non configurée');passed('lexical_fallback_without_model')
                service.grant('INC-DEMO-ABA','LECTEUR-A','SUMMARY');page.locator('#logout').click();login('LECTEUR-A');page.get_by_role('button',name='INC-DEMO-ABA · RESOLVED_VERIFIED').click();expect(page.locator('#context')).to_contain_text('lecture seule');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');assert not page.locator('#evaluate').count();assert not page.locator('#export').count();passed('shared_read_only')
                page.locator('#logout').click();login('AUTHOR-A');click('navgov');page.get_by_role('button',name='submit',exact=True).click();expect(page.locator('#versions')).to_contain_text('DEMO-P01-v3 · IN_REVIEW');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');page.locator('#logout').click();login('APPROVER-A');click('navgov');page.get_by_role('button',name='approve',exact=True).click();expect(page.locator('#versions')).to_contain_text('DEMO-P01-v3 · APPROVED');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');page.locator('#logout').click();login('PUBLISHER-A');click('navgov');page.get_by_role('button',name='publish',exact=True).click();expect(page.locator('#versions')).to_contain_text('DEMO-P01-v3 · PUBLISHED');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');passed('separate_governance_roles')
                page.locator('#logout').click();login('AGENT-A');click('navdocs');expect(page.locator('#query')).to_have_value('');expect(page.locator('#documents')).to_contain_text('DEMO-P01-v3');expect(page.locator('#documents')).not_to_contain_text('DEMO-P01-v2')
                page.locator('#query').fill('CHK-01');page.get_by_role('button',name='Rechercher').click();expect(page.locator('#documents')).to_contain_text('Aucun passage pertinent');expect(page.locator('#documents')).not_to_contain_text('DEMO-P01-v2');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true')
                page.locator('#query').fill('CHK-03');page.get_by_role('button',name='Rechercher').click();expect(page.locator('#documents')).to_contain_text('DEMO-P01-v3');expect(page.locator('#documents')).to_contain_text('CHK-03');expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');passed('published_replacement_visible')
                click('navhome');expect(page.locator('#homecases')).to_contain_text('INC-DEMO-ABA');expect(page.locator('#homecases')).to_contain_text('Résolution vérifiée');page.screenshot(path=str(out/'06_dashboard.png'),full_page=True);passed('dashboard_live_counts');page.set_viewport_size({'width':1024,'height':768});click('navdesk');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.set_viewport_size({'width':390,'height':844});page.get_by_role('button',name='INC-DEMO-ABA · RESOLVED_VERIFIED').click();expect(page.locator('#app')).not_to_have_attribute('aria-busy','true');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.keyboard.press('Tab');assert page.evaluate('document.activeElement !== document.body');page.screenshot(path=str(out/'05_mobile.png'),full_page=True);passed('mobile_width_keyboard_smoke')
                assert all(x.startswith(base+'/') for x in requests),requests;assert not errors,errors;passed('no_external_browser_requests_or_js_errors');browser.close()
        finally:
            server.should_exit=True;thread.join(10);sock.close()
    return {'status':'PASS_BROWSER_G5B2','checks':checks,'checks_passed':len(checks),'synthetic_only':True,'backend':'postgres-test' if dsn else 'sqlite-test','transport':'HTTP loopback','external_requests':0,'js_errors':errors}

def main():
    p=argparse.ArgumentParser();p.add_argument('--browser',default=os.getenv('REKOA_CHROMIUM'));p.add_argument('--out',default='evidence/local/browser-g5b2');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local')
    try:r=run(out,a.browser)
    except Exception as e:
        r={'status':'FAIL_BROWSER_G5B2','error':str(e)};out.mkdir(parents=True,exist_ok=True);(out/'report.json').write_text(json.dumps(r,indent=2));raise
    (out/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
