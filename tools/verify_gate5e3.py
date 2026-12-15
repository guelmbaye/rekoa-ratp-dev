"""G5e3: informational intake, previous real inference evidence not rerun."""
import argparse,hashlib,json,os,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5c1 import execute_group
from tools.http_g5e3 import run
from tools.eval_g5e2 import DATA

def upstream():
    d=ROOT/'evidence/upstream';m=json.loads((d/'gate5e2_hotfix2_manifest.json').read_text());r=json.loads((d/'gate5e2_operator_summary.json').read_text())
    assert m['release']=='0.6.6' and len(m['files'])==253 and r['status']=='PASS_GATE5E2' and r['hotfix']==2 and r['persistent_worker']=='PASS_REAL_PERSISTENT_WORKER' and r['exit_code']==0 and not r['errors']
    assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] and (ROOT/x['path']).stat().st_size==x['bytes'] for x in m['files'])
    assert hashlib.sha256(DATA.read_bytes()).hexdigest()==r['dataset_sha256']
    return {'status':'PASS_UPSTREAM_FILES','unchanged_files':253,'operator_report_kind':r['kind'],'prior_status':r['status'],'quality_claim':'NOT_DEMONSTRATED'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--image-id');p.add_argument('--out',default='evidence/local/gate5e3.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be under evidence/local')
    out.parent.mkdir(parents=True,exist_ok=True);errors=[];tests={};http={};proof={};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Dedicated test DSN required')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream '+type(e).__name__)
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False),('gate5b2_local','tests.unit.test_pg_rank',16,False),('gate5c1_sqlite','tests.unit.test_extraction',32,False),('gate5c2_sqlite','tests.unit.test_ai_review',28,False),('gate5e1_sqlite','tests.unit.test_natural_review',18,False),('gate5e2_worker','tests.unit.test_persistent_worker',25,False),('gate5e3_sqlite','tests.unit.test_information',38,False)]
        if dsn:suites.append(('gate5e3_postgres','tests.unit.test_information',38,True))
        tests.update(execute_group(suites));tests.update(execute_group(suites,True))
        for key,module,n,pg in suites:
            t=tests[key]
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=run(connection);http[label]=r
                if r['status']!='PASS_HTTP_G5E3' or r['checks_passed']!=11:errors.append('HTTP '+label)
            except Exception as e:
                detail=str(e) if isinstance(e,AssertionError) and str(e) in {'OPERATIONAL_MANIFEST_CHANGED','INFORMATION_REFERENCE_MATCHED_OPERATIONAL','INFORMATION_NAMESPACE_BOUNDARY','OPERATIONAL_REFERENCE_REGRESSION','OPERATIONAL_FTS_REGRESSION'} else None
                errors.append('HTTP '+label+' '+type(e).__name__+(' '+detail if detail else ''))
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(dsn and tests.get('gate5e3_postgres',{}).get('exit_code')==0 and all(http.get(k,{}).get('status')=='PASS_HTTP_G5E3' for k in ('sqlite','postgres')))
    status='FAIL_GATE5E3' if errors else 'PASS_GATE5E3' if success else 'HOLD_POSTGRES_VALIDATION'
    r={'release':'0.6.7','hotfix':1,'gate':'5e3','status':status,'full_gate_status':'HOLD_GATE5_OPERATIONAL_IMPORT_INDEPENDENT_EVALUATION_OS_ISOLATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'operator_image_id':a.image_id,'real_llm':'UPSTREAM_REPORTED_NOT_RERUN','browser':'UPSTREAM_REPORTED_NOT_RERUN','gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'scope':'INFORMATION_ONLY_TEXT_JSON_NO_OPERATIONAL_AUTHORITY'}
    out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='tests'},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
