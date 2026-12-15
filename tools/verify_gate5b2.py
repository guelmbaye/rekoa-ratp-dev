"""Verify real CPU inference separately from synthetic regression; HOLD unless all required runs pass."""
import argparse,hashlib,json,os,sys,math,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5b1 import upstream as earlier, model_probe
from tools.verify_gate5a import EXPECTED
from tools.http_g5b2 import run as http_run

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate5b1_manifest.json').read_text());p=f/'gate5b1_report.json';r=json.loads(p.read_text());prov=json.loads((f/'gate5b1_provenance.json').read_text());assert prov['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest() and prov['kind']=='OPERATOR_REPORTED_NOT_RERUN'
    assert r['status']=='PASS_GATE5B1' and r['package']['registered_files']==180 and not r['errors'] and len(m['files'])==180 and r['semantic_model']['status']=='PASS_REAL_LOCAL_EMBEDDINGS'
    assert all(r['browser'][k]['checks_passed']==27 and r['http'][k]['checks_passed']==10 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'))
    assert all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files']);return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate5b1':'PASS_GATE5B1','unchanged_files':180,'earlier':earlier()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--http-only',action='store_true');p.add_argument('--browser');p.add_argument('--model-dir');p.add_argument('--image-id');p.add_argument('--threads',type=int,default=2);p.add_argument('--out',default='evidence/local/gate5b2.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local');out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};http={};browser={};proof={};model={'status':'NOT_RUN'};embedder=None;extension={'status':'NOT_RUN'};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Missing dedicated PostgreSQL test DSN')
    if dsn:
        try:
            from packages.adapters.store import Database
            from packages.retrieval.postgres_rank import extension_info
            extension={'status':'PASS_EXTENSION_PROBE',**extension_info(Database(dsn,postgres=True))}
        except Exception as e:errors.append('PostgreSQL vector extension '+type(e).__name__)
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence invalid: '+type(e).__name__)
        if a.model_dir:
            try:embedder,model=model_probe(a.model_dir,a.threads)
            except Exception as e:model={'status':'FAIL_REAL_LOCAL_EMBEDDINGS','error_type':type(e).__name__};errors.append('Model probe failed; inspect provisioning and dependencies')
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False),('gate5b2_local','tests.unit.test_pg_rank',16,False)]
        if dsn:suites.extend([('gate5a_postgres','tests.unit.test_retrieval',33,True),('gate5b1_postgres','tests.unit.test_hybrid',21,True),('gate5b2_postgres','tests.unit.test_pg_rank_live',13,True)])
        for key,module,n,pg in suites:
            t=execute(module,postgres=pg);tests[key]=t
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        expected=EXPECTED|{'exact_citation_and_read_only','ranking_backend_verified','real_model_cross_language_retrieval' if embedder else 'lexical_fallback_without_model'}
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=http_run(connection,embedder);http[label]=r
                if r['status']!='PASS_HTTP_G5B2' or r['checks_passed']!=11:errors.append('HTTP '+label)
            except Exception as e:errors.append('HTTP '+label+' '+type(e).__name__)
            if not a.http_only:
                try:
                    from tools.browser_g5b2 import run
                    r=run(out.parent/('browser-g5b2-'+label),a.browser,connection,embedder);browser[label]=r
                    if r['status']!='PASS_BROWSER_G5B2' or set(r['checks'])!=expected or r['checks_passed']!=28 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                except Exception as e:browser[label]={'status':'FAIL_OR_BLOCKED_BROWSER','error':str(e)[:1500]}
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(extension['status']=='PASS_EXTENSION_PROBE' and tests.get('gate5b2_postgres',{}).get('exit_code')==0 and embedder and model['status']=='PASS_REAL_LOCAL_EMBEDDINGS' and all(browser.get(k,{}).get('status')=='PASS_BROWSER_G5B2' and http.get(k,{}).get('status')=='PASS_HTTP_G5B2' for k in ('sqlite','postgres')))
    status='FAIL_GATE5B2' if errors else 'PASS_GATE5B2' if success else 'HOLD_PGVECTOR_REAL_MODEL_BROWSER_VALIDATION'
    r={'release':'0.6.2','gate':'5b2','status':status,'full_gate_status':'HOLD_GATE5_LLM_INGESTION_AND_EVALUATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'browser':browser,'semantic_model':model,'postgres_vector':extension,'operator_image_id':a.image_id,'llm_status':'NOT_RUN','gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'deferred':['Persistent vector indexing and calibrated semantic retrieval','Generic signed ingestion and document review','Local isolated LLM, strict extraction and human confirmation','Model process isolation, inference timeout, dependency hashes and OS network isolation','Independent evaluation, offline release, manual UX review']}
    out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream')},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
