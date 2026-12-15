import argparse,hashlib,json,os,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5c1 import execute_group
from tools.http_g5e1 import run
from packages.extraction.local_llm import LocalLLM

CHANGED=['apps/pcm_5c2/index.html', 'apps/pcm_5c2/pcm.js', 'packages/application/workspace.py', 'packages/domain/incident.py', 'packages/extraction/contract.py', 'tools/llm_worker.py']

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate5c2_manifest.json').read_text());p=f/'gate5c2_report.json';r=json.loads(p.read_text());prov=json.loads((f/'gate5c2_provenance.json').read_text())
    assert prov['kind']=='OPERATOR_REPORTED_NOT_RERUN' and prov['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    assert r['status']=='PASS_GATE5C2' and r['package']['registered_files']==228 and len(m['files'])==228 and not r['errors']
    assert set(r['tests'])==set(r['test_counts']) and all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(r['real_llm'][k]['status']=='PASS_HTTP_REAL_G5C2' and r['real_llm'][k]['checks_passed']==8 and r['http_fixture'][k]['checks_passed']==8 and r['browser'][k]['status']=='PASS_BROWSER_G5C2' and r['browser'][k]['checks_passed']==9 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'))
    changed=[x['path'] for x in m['files'] if hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()!=x['sha256']]
    assert changed==prov['changed_files'] and set(changed)==set(CHANGED)
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate5c2':'PASS_GATE5C2','unchanged_files':228-len(changed),'changed_files':changed,'earlier':r['upstream']}
def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--timeout',type=int,default=180);p.add_argument('--image-id');p.add_argument('--browser');p.add_argument('--out',default='evidence/local/gate5e1.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be under evidence/local')
    out.parent.mkdir(parents=True,exist_ok=True);errors=[];tests={};http={};real={};browser={};proof={};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None;llm=None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Dedicated test DSN required')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence invalid: '+type(e).__name__)
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False),('gate5b2_local','tests.unit.test_pg_rank',16,False),('gate5c1_sqlite','tests.unit.test_extraction',32,False),('gate5c2_sqlite','tests.unit.test_ai_review',28,False),('gate5e1_sqlite','tests.unit.test_natural_review',18,False)]
        if dsn:suites.append(('gate5e1_postgres','tests.unit.test_natural_review',18,True))
        tests.update(execute_group(suites));tests.update(execute_group(suites,True))
        for key,module,n,pg in suites:
            t=tests[key]
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        if a.llm_dir:
            try:llm=LocalLLM(a.llm_dir,a.threads,a.timeout)
            except Exception as e:errors.append('LLM configuration: '+type(e).__name__)
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=run(connection);http[label]=r
                if r['status']!='PASS_HTTP_FIXTURE_G5E1' or r['checks_passed']!=9:errors.append('HTTP fixture '+label)
            except Exception as e:errors.append('HTTP fixture '+label+' '+type(e).__name__)
            if llm:
                try:
                    r=run(connection,llm);real[label]=r
                    if r['status']!='PASS_HTTP_REAL_G5E1' or r['checks_passed']!=9:errors.append('Real model '+label)
                except Exception as e:real[label]={'status':'FAIL_HTTP_REAL_G5E1','error_type':type(e).__name__};errors.append('Real model '+label+' failed')
                try:
                    from tools.browser_g5e1 import run as run_browser
                    r=run_browser(out.parent/('browser-g5e1-'+label),connection,llm,a.browser);browser[label]=r
                    if r['status']!='PASS_BROWSER_G5E1' or r['checks_passed']!=10 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                except Exception as e:browser[label]={'status':'FAIL_BROWSER_G5E1','error_type':type(e).__name__};errors.append('Browser '+label+' failed')
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(dsn and llm and tests.get('gate5e1_postgres',{}).get('exit_code')==0 and all(real.get(k,{}).get('status')=='PASS_HTTP_REAL_G5E1' and browser.get(k,{}).get('status')=='PASS_BROWSER_G5E1' for k in ('sqlite','postgres')))
    status='FAIL_GATE5E1' if errors else 'PASS_GATE5E1' if success else 'HOLD_REAL_LLM_BROWSER_POSTGRES_VALIDATION'
    r={'release':'0.6.5','gate':'5e1','status':status,'full_gate_status':'HOLD_GATE5_PERSISTENT_WORKER_INGESTION_EVALUATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http_fixture':http,'real_llm':real,'browser':browser,'llm_status':'PASS_REAL_LOCAL_LLM_NATURAL_SMOKE' if success and not errors else 'NOT_RUN' if not llm else 'PARTIAL_OR_FAILED','operator_image_id':a.image_id,'gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'deferred':['Broader free-text extraction, independent multilingual evaluation; current lexicon is synthetic and constrained','Persistent inference worker and OS sandbox','Generic signed ingestion and independent evaluation','Manual UX review and offline release']}
    out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream')},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
