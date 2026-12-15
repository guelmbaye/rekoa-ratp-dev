"""Gate 5a reference retrieval; real semantic model is explicitly NOT_RUN."""
import argparse,hashlib,json,os,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate4c import upstream as prior, EXPECTED
from tools.http_g5a import run as http_run

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate4c_manifest.json').read_text());r=json.loads((f/'gate4c_report.json').read_text());assert len(m['files'])==146 and r['status']=='PASS_GATE4C' and r['full_gate_status']=='HOLD_GATE4_MANUAL_UX_REVIEW' and r['package']['registered_files']==146 and not r['errors'];assert all(r['browser'][k]['checks_passed']==25 and r['http'][k]['checks_passed']==8 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'));assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files']);return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','unchanged_files':146,'gate4c':'PASS_GATE4C','gate4_manual_ux':'HOLD','earlier':prior()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--http-only',action='store_true');p.add_argument('--browser');p.add_argument('--out',default='evidence/local/gate5a.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local');out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};http={};browser={};proof={};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Missing dedicated PostgreSQL test DSN')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence invalid: '+type(e).__name__)
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False)]
        if dsn:suites.append(('gate5a_postgres','tests.unit.test_retrieval',33,True))
        for key,module,n,pg in suites:
            t=execute(module,postgres=pg);tests[key]=t
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=http_run(connection);http[label]=r
                if r['status']!='PASS_HTTP_G5A' or r['checks_passed']!=9:errors.append('HTTP '+label)
            except Exception as e:errors.append('HTTP '+label+' '+type(e).__name__)
            if not a.http_only:
                try:
                    from tools.browser_g5a import run
                    r=run(out.parent/('browser-g5a-'+label),a.browser,connection);browser[label]=r
                    if r['status']!='PASS_BROWSER_G5A' or set(r['checks'])!=EXPECTED|{'exact_citation_and_read_only'} or r['checks_passed']!=26 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                except Exception as e:browser[label]={'status':'FAIL_OR_BLOCKED_BROWSER','error':str(e)[:1500]}
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=all(browser.get(k,{}).get('status')=='PASS_BROWSER_G5A' for k in ('sqlite','postgres'))
    status='FAIL_GATE5A' if errors else 'PASS_GATE5A' if success else 'HOLD_BROWSER_POSTGRES_VALIDATION'
    r={'release':'0.6.0','gate':'5a','status':status,'full_gate_status':'HOLD_GATE5_REAL_MODELS_AND_INGESTION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'browser':browser,'semantic_model_status':'NOT_RUN','vector_tests':'FIXTURE_VECTORS_ONLY','llm_status':'NOT_RUN','gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'deferred':['PostgreSQL FTS / pgvector and real offline embedding model','Generic signed ingestion and document review','Local isolated LLM, strict extraction and human confirmation','Independent evaluation, offline release, manual UX review']}
    out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream')},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
