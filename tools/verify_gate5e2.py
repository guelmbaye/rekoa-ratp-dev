"""G5e2 worker and exploratory evaluation; no independent-quality claim."""
import argparse,hashlib,json,os,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5c1 import execute_group
from tools.http_g5e1 import run
from tools.eval_g5e2 import evaluate,DATA
from packages.extraction.local_llm import LocalLLM
from packages.extraction.persistent import safe_error

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate5e1_manifest.json').read_text());p=f/'gate5e1_report.json';r=json.loads(p.read_text());pr=json.loads((f/'gate5e1_provenance.json').read_text())
    assert pr['kind']=='OPERATOR_REPORTED_NOT_RERUN' and pr['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    assert r['status']=='PASS_GATE5E1' and r['llm_status']=='PASS_REAL_LOCAL_LLM_NATURAL_SMOKE' and r['package']['registered_files']==240 and len(m['files'])==240 and not r['errors']
    assert set(r['tests'])==set(r['test_counts']) and all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(r['real_llm'][k]['status']=='PASS_HTTP_REAL_G5E1' and r['real_llm'][k]['checks_passed']==9 and r['http_fixture'][k]['checks_passed']==9 and r['browser'][k]['status']=='PASS_BROWSER_G5E1' and r['browser'][k]['checks_passed']==10 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'))
    changed=[x['path'] for x in m['files'] if hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()!=x['sha256']]
    assert changed==['packages/extraction/local_llm.py']
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate5e1':'PASS_GATE5E1','unchanged_files':239,'changed_files':changed}
def probe(llm):
    from packages.extraction.contract import candidates,proposals
    t="La référence de l'équipement est lisible. La fiche de suivi est indisponible."
    cs=candidates(t,{'C1','C2'});rows=[]
    for i in range(3):
        start=time.perf_counter();d=llm.infer(cs);actual=proposals(t,cs,d['outputs'])
        assert [(x['code'],x['value']) for x in actual]==[('C1',True),('C2',False)]
        rows.append({k:d[k] for k in ('worker_pid','request_number','load_ms','inference_ms')}|{'elapsed_ms':round((time.perf_counter()-start)*1000,2)})
    assert len({x['worker_pid'] for x in rows})==1 and [x['request_number'] for x in rows]==[1,2,3] and rows[0]['load_ms']>0 and all(x['load_ms']==0 for x in rows[1:]) and llm.worker.starts==1
    # terminate the real child; next explicit request may cold start; no replay
    llm.worker.process.kill();llm.worker.process.wait(timeout=5)
    d=llm.infer(cs);assert d['request_number']==1 and d['load_ms']>0 and llm.worker.starts==2
    assert [(x['code'],x['value']) for x in proposals(t,cs,d['outputs'])]==[('C1',True),('C2',False)]
    return {'status':'PASS_REAL_PERSISTENT_WORKER','checks':['same_process','cold_load_once','two_warm_requests','same_proposals','explicit_restart_after_exit'],'runs':rows,'restart':{k:d[k] for k in ('worker_pid','request_number','load_ms','inference_ms')}}
def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--timeout',type=int,default=180);p.add_argument('--image-id');p.add_argument('--browser');p.add_argument('--out',default='evidence/local/gate5e2.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be under evidence/local')
    out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};http={};real={};browser={};proof={};persistent={};evaluation={};llm=None
    pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Dedicated test DSN required')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence '+type(e).__name__)
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False),('gate5b2_local','tests.unit.test_pg_rank',16,False),('gate5c1_sqlite','tests.unit.test_extraction',32,False),('gate5c2_sqlite','tests.unit.test_ai_review',28,False),('gate5e1_sqlite','tests.unit.test_natural_review',18,False),('gate5e2_worker','tests.unit.test_persistent_worker',25,False)]
        if dsn:suites.append(('gate5e1_postgres','tests.unit.test_natural_review',18,True))
        tests.update(execute_group(suites));tests.update(execute_group(suites,True))
        for key,module,n,pg in suites:
            t=tests[key]
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        try:evaluation=evaluate()
        except Exception as e:errors.append('Baseline evaluation '+type(e).__name__)
        if a.llm_dir and not errors:
            try:
                llm=LocalLLM(a.llm_dir,a.threads,a.timeout,persistent=True)
                print('Real cold/warm worker probe',file=sys.stderr,flush=True)
                persistent=probe(llm)
                print('24-case development evaluation',file=sys.stderr,flush=True)
                evaluation=evaluate(llm)
                if evaluation['totals']['llm']['errors']:errors.append('Real evaluation runtime errors')
            except Exception as e:
                persistent={'status':'FAIL_REAL_PERSISTENT_WORKER','diagnostic':safe_error(e)}
                errors.append('Persistent model '+str(persistent['diagnostic']))
        try:
            for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
                try:
                    r=run(connection);http[label]=r
                    if r['status']!='PASS_HTTP_FIXTURE_G5E1' or r['checks_passed']!=9:errors.append('HTTP fixture '+label)
                except Exception as e:errors.append('HTTP fixture '+label+' '+type(e).__name__)
                if llm and persistent.get('status')=='PASS_REAL_PERSISTENT_WORKER':
                    try:
                        r=run(connection,llm);real[label]=r
                        if r['status']!='PASS_HTTP_REAL_G5E1' or r['checks_passed']!=9:errors.append('Real HTTP '+label)
                    except Exception as e:errors.append('Real HTTP '+label+' '+type(e).__name__)
                    try:
                        from tools.browser_g5e1 import run as browser_run
                        r=browser_run(out.parent/('browser-g5e2-'+label),connection,llm,a.browser);browser[label]=r
                        if r['status']!='PASS_BROWSER_G5E1' or r['checks_passed']!=10 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                    except Exception as e:errors.append('Browser '+label+' '+type(e).__name__)
        finally:
            if llm:llm.close()
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(dsn and persistent.get('status')=='PASS_REAL_PERSISTENT_WORKER' and 'llm' in evaluation.get('totals',{}) and all(real.get(k,{}).get('status')=='PASS_HTTP_REAL_G5E1' and browser.get(k,{}).get('status')=='PASS_BROWSER_G5E1' for k in ('sqlite','postgres')))
    status='FAIL_GATE5E2' if errors else 'PASS_GATE5E2' if success else 'HOLD_REAL_PERSISTENT_WORKER_BROWSER_POSTGRES'
    r={'release':'0.6.6','hotfix':2,'gate':'5e2','status':status,'full_gate_status':'HOLD_GATE5_INGESTION_INDEPENDENT_EVALUATION_OS_ISOLATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http_fixture':http,'real_llm':real,'browser':browser,'persistent_worker':persistent,'evaluation':evaluation,'dataset_sha256':hashlib.sha256(DATA.read_bytes()).hexdigest(),'operator_image_id':a.image_id,'gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True}
    out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream','evaluation')}|{'evaluation_summary':evaluation.get('totals',{})},indent=2))
    return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
