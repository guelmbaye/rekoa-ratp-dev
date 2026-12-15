"""Unified browser path; fixture by default, optional locked actual local models."""
import argparse,json,socket,threading,time,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright,expect
import uvicorn
from apps.api.pcm_8b import create_pcm_app
from tools.release_g8b import preflight,seed_unified
from tools.demo_g4b import demo
from tests.unit.test_extraction import Fixture
from tests.unit.test_hybrid import Fixture as Embedding

def run(out,history,embedding,llm,real=False,browser_path=None):
    checks=[];requests=[];errors=[];out.mkdir(parents=True,exist_ok=True)
    with demo() as (s,t):
        app=create_pcm_app(s,history,embedding,llm);token=seed_unified(s,app,t)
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
                def idle():expect(page.locator('#app')).not_to_have_attribute('aria-busy','true',timeout=240000)
                def click(id):page.locator('#'+id).click();idle()
                def above_fold(id):
                    page.evaluate('window.scrollTo(0,0)');box=page.locator('#'+id).bounding_box();assert box and box['y']>=0 and box['y']+box['height']<=768,('NEXT_ACTION_BELOW_FOLD',id,box)
                
                expect(page.locator('#login')).to_be_visible();page.locator('#token').fill(token);page.get_by_role('button',name='Ouvrir la session').click();idle();expect(page.locator('#metrics .metric[data-kind=total] strong')).to_have_text('5');checks.append('single_session_dashboard')
                page.locator('#homecases .homecase').filter(has_text='LAB-AI-01').get_by_role('button',name='Ouvrir le dossier').click();idle();above_fold('adaptive-begin');click('adaptive-begin');expect(page.locator('#focus-inline #asset')).to_be_visible();page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');above_fold('confirmcontext');checks.append('initial_actions_above_fold_1366x768');click('confirmcontext');click('focus-ai');expect(page.locator('#ai-analyze')).to_be_visible();click('ai-analyze');expect(page.locator('#ai-review-result')).to_contain_text('Modèle local exécuté' if real else 'Modèle de test');expect(page.locator('#evidence')).to_contain_text('Aucune preuve enregistrée');checks.append('ai_preview_no_write')
                expect(page.locator('#ai-review-result .item')).to_have_count(2);expect(page.locator('#ai-review-result .item').nth(0)).to_contain_text('(C1) · Vrai');expect(page.locator('#ai-review-result .item').nth(1)).to_contain_text('C2');page.locator('#ai-choice-0').select_option('CONFIRM');page.locator('#ai-reason-0').fill('Observation humaine vérifiée dans le dossier de simulation');page.get_by_role('button',name='Proposition suivante').click();page.locator('#ai-choice-1').select_option('REJECT');page.locator('#ai-reason-1').fill('Disponibilité actuelle à établir');checks.append('single_ai_proposal_visible');assert page.locator('#ai-review-result > .item:visible').count()==1;page.screenshot(path=str(out/'01_ai_review.png'),full_page=True);click('ai-review-submit');click('focus-sources');expect(page.locator('#evidence')).to_contain_text('Confirmée par un humain');expect(page.locator('#caseid')).to_have_text('LAB-AI-01');checks.append('review_same_incident')
                # A confirmed positive C1 is required for this rehearsal. If real model
                # did not correctly extract it, fail the demonstration, never correct silently.
                click('focus-work');click('adaptive-evaluate');expect(page.locator('#check')).to_be_visible();expect(page.locator('#sources')).to_contain_text('DEMO-P01-v2');checks.append('g2_next_authorized_check');assert page.locator('#focus-case .focus-layout > section:visible').count()==1;assert not page.locator('#focus-queue').is_visible();checks.append('single_work_surface');expect(page.locator('.focus-source-excerpt')).to_contain_text('CHK-01');above_fold('check');checks.append('check_above_fold_1366x768');page.screenshot(path=str(out/'02a_work_check.png'),full_page=True);click('focus-sources');page.get_by_role('button',name='Consulter le document complet').click();idle();page.get_by_role('button',name='Consulter le document complet').click();idle();expect(page.locator('#sources [data-full-document]')).to_have_count(1);checks.append('single_document_panel');page.screenshot(path=str(out/'02_next_check.png'),full_page=True)
                click('focus-work');page.locator('#checkval').select_option('true');click('check');click('adaptive-evaluate');click('accept');expect(page.locator('#lab-context')).to_be_hidden();click('startguide');click('step');click('requestverification');click('verify');expect(page.locator('#notice')).to_contain_text('OUTCOME_NOT_VERIFIED');checks.append('unverified_closure_refused');page.locator('#outval').select_option('true');click('outcome');expect(page.locator('#decision')).to_contain_text('Preuve positive enregistrée');expect(page.locator('#outcome')).not_to_be_visible();expect(page.locator('#verify')).to_be_visible();checks.append('proof_already_recorded');page.screenshot(path=str(out/'03_result_ready.png'),full_page=True);click('verify');expect(page.locator('#summary')).to_contain_text('Résolution vérifiée');expect(page.locator('#progress')).to_contain_text('preuve synthétique');checks.append('verified_simulated_outcome');click('focus-sources');expect(page.locator('.focus-confirmed')).to_be_visible();expect(page.locator('.focus-evidence-history')).not_to_have_attribute('open','');checks.append('current_evidence_separate');click('focus-work');page.screenshot(path=str(out/'04_verified.png'),full_page=True)
                click('navdocs');page.locator('#query').fill('no physical action');page.locator('#searchform button').click();idle();expect(page.locator('#documents')).to_contain_text('DEMO-P01-v2 / S3');expect(page.locator('#documents')).to_contain_text('Modèle local exécuté' if real else 'Vecteurs de test uniquement');checks.append('same_session_hybrid_retrieval');click('kb-information');page.locator('#info-query').fill('INFO-REPERE-PCM-v1');page.locator('#info-search button').click();idle();expect(page.locator('#info-results')).to_contain_text('FORM-SUIVI-A');checks.append('informational_catalog');click('navhome');expect(page.locator('#metrics .metric[data-kind=RESOLVED_VERIFIED] strong')).to_have_text('2');checks.append('updated_dashboard')
                page.locator('#homecases .homecase').filter(has_text='LAB-02').get_by_role('button',name='Ouvrir le dossier').click();idle();expect(page.locator('#ai-center')).to_be_hidden();click('focus-history');expect(page.locator('#technical-review')).to_be_visible();checks.append('other_case_technical_memory_available');
                click('focus-work');click('adaptive-begin');page.locator('#asset').select_option('DEMO-A');page.locator('#scope').select_option('A');click('confirmcontext');page.locator('#adaptive-c1').select_option('true');click('adaptive-report');expect(page.locator('#focus-inline .focus-pending')).to_be_visible();page.locator('#focus-inline .focus-pending').get_by_role('button',name='Confirmer C1').click();idle();click('adaptive-evaluate');expect(page.locator('#check')).to_be_visible();checks.append('manual_review_inline');click('focus-context');page.locator('#asset').select_option('DEMO-B');expect(page.locator('#check')).to_be_hidden();expect(page.locator('#focus-inline #asset')).to_be_visible();page.locator('#scope').select_option('B');click('confirmcontext');expect(page.locator('#check')).to_be_hidden();checks.append('dirty_context_revokes_visible_action');
                click('focus-back');expect(page.locator('#focus-queue')).to_be_visible();page.locator('#queue button').filter(has_text='LAB-03').click();idle();click('adaptive-begin');click('evaluate');click('prepare');click('preview');click('transfer');expect(page.locator('#progress')).to_contain_text('incident non résolu');checks.append('escalation_not_resolution');
                for w in (1366,1024,390):
                    page.set_viewport_size({'width':w,'height':768});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'REFLOW'
                    for view in ('context','sources','history','work'):
                        click('focus-'+view);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'REFLOW_'+view
                checks.append('reflow');click('logout');expect(page.locator('#login')).to_be_visible();expect(page.locator('#ai-center')).to_be_empty();expect(page.locator('#technical-context')).to_be_empty();checks.append('logout_cleanup');assert not [r for r in requests if not r.startswith(base+'/')] and not errors,(requests,errors);checks.append('no_external_browser_requests_or_js_errors');b.close()
        finally:server.should_exit=True;thread.join(15);sock.close()
    return {'status':'PASS_BROWSER_G8B_REAL_MODELS' if real else 'PASS_BROWSER_G8B_FIXTURE','checks':checks,'checks_passed':len(checks),'backend':'sqlite-test','external_requests':0,'js_errors':[],'fixture_only':not real,'real_model_inference_executed':real,'history':history.summary(),'industrial_validation':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/browser_g8b');p.add_argument('--browser-path');p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');p.add_argument('--model-dir');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    out.mkdir(parents=True,exist_ok=True);llm=None;real=bool(a.model_dir and a.llm_dir)
    try:
        _,h=preflight(a.outage_csv,a.require_october_export,a.model_dir,a.llm_dir,threads=a.threads)
        if real:
            from packages.retrieval.local_embedding import LocalEmbedding
            from packages.extraction.local_llm import LocalLLM
            emb=LocalEmbedding(a.model_dir,a.threads);llm=LocalLLM(a.llm_dir,a.threads,persistent=True)
        else:emb=Embedding();llm=Fixture()
        r=run(out,h,emb,llm,real,a.browser_path)
    except Exception as e:r={'status':'FAIL_OR_BLOCKED_BROWSER_G8B','error':type(e).__name__+': '+str(e)[:2000],'real_model_inference_executed':'NOT_ESTABLISHED','industrial_validation':False}
    finally:
        if real and llm:llm.close()
    (out/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2,ensure_ascii=False));return int(r['status'].startswith('FAIL'))
if __name__=='__main__':raise SystemExit(main())
