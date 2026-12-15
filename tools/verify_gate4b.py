"""G4b acceptance: immutable G4a baseline, actual HTTP and browser scenarios.
No claim of PostgreSQL or browser success if not executed. Use disposable PostgreSQL only.
"""
import argparse,hashlib,json,os,platform,sys,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate4a import proof as gate3_proof,COUNTS,MODULES
from tools.http_g4b import run as http_run
EXPECTED={'login_wall','dashboard_directory','business_first_technical_disclosure','nominal_authorized_source','unsaved_context_disables_evaluation','context_mutation_blocks','real_http_409_stale_decision','explicit_check_result','aba_reconfirmation_new_decision','unproven_outcome_refused','verified_outcome','controlled_export','blocked_manual_transfer','lexical_library','shared_read_only','separate_governance_roles','published_replacement_visible','dashboard_live_counts','mobile_width_keyboard_smoke','no_external_browser_requests_or_js_errors'}
def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate4a_manifest.json').read_text());r=json.loads((f/'gate4a_report.json').read_text());assert len(m['files'])==120 and r['status']=='PASS_GATE4A' and r['hotfix']==1 and r['browser']['checks_passed']==15 and r['http']['checks_passed']==7 and r['package']['registered_files']==120 and not r['errors'];assert r['browser']['external_requests']==0 and not r['browser']['js_errors'];assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files']);return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','unchanged_files':120,'gate4a':'PASS_GATE4A','earlier':gate3_proof()}
def main():
    p=argparse.ArgumentParser();p.add_argument('--browser');p.add_argument('--http-only',action='store_true');p.add_argument('--postgres',action='store_true');p.add_argument('--out',default='evidence/local/gate4b.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local');out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};prev={};http={};browser={};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if a.postgres and not dsn:errors.append('Missing dedicated PostgreSQL test DSN')
    if pkg['errors']:errors.append('Package integrity')
    if not errors:
        try:prev=upstream()
        except Exception as e:errors.append('Upstream: '+repr(e))
        # Run only SQLite regression here, even if a PostgreSQL test DSN is present.
        old=os.environ.pop('REKOA_TEST_POSTGRES_DSN',None)
        try:
            for (k,n),module in zip(COUNTS.items(),MODULES):
                t=execute('tests.unit.'+module);tests[k]=t
                if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(k+' failed')
        finally:
            if old is not None:os.environ['REKOA_TEST_POSTGRES_DSN']=old
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                http[label]=http_run(connection);assert http[label]['status']=='PASS_HTTP_G4B' and http[label]['checks_passed']==7
            except Exception as e:errors.append('HTTP '+label+': '+repr(e))
            if not a.http_only and not errors:
                try:
                    from tools.browser_g4b import run
                    b=run(out.parent/('browser-g4b-'+label),a.browser,connection);assert b['status']=='PASS_BROWSER_G4B' and b['checks_passed']==len(EXPECTED) and set(b['checks'])==EXPECTED and b['external_requests']==0 and not b['js_errors'];browser[label]=b
                except Exception as e:browser[label]={'status':'FAIL_OR_BLOCKED_BROWSER','error':str(e)}
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    sqlite_ok=browser.get('sqlite',{}).get('status')=='PASS_BROWSER_G4B';pg_ok=browser.get('postgres',{}).get('status')=='PASS_BROWSER_G4B'
    status='FAIL_GATE4B' if errors else 'PASS_GATE4B' if sqlite_ok and pg_ok else 'HOLD_POSTGRES_BROWSER' if sqlite_ok and not a.postgres else 'HOLD_BROWSER_VALIDATION'
    report={'release':'0.5.1','gate':'4b','status':status,'full_gate_status':'HOLD_GATE4_ARCHITECTURE_UX','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'package':pkg,'upstream':prev,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'browser':browser,'errors':errors,'synthetic_only':True,'deferred':['Next.js migration or explicit architecture decision','full UX-T01–09 acceptance incl zoom/accessibility and resilience','G5–G7']}
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:report[k] for k in ('release','gate','status','full_gate_status','package','test_counts','http','browser','errors')},indent=2));return 1 if errors else 0 if status=='PASS_GATE4B' else 2
if __name__=='__main__':raise SystemExit(main())
