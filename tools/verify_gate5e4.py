"""G5e4 targeted regression: validate frozen G5e3 and both DB/browser paths."""
import argparse,hashlib,json,os,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate5c1 import execute_group
from tools.http_g5e3 import run as http_run
from tools.http_g5e4 import run as asgi_run

def upstream():
    d=ROOT/'evidence/upstream';p=d/'gate5e3_operator_report.json';m=json.loads((d/'gate5e3_hotfix1_manifest.json').read_text());r=json.loads(p.read_text());prov=json.loads((d/'gate5e3_provenance.json').read_text());assert prov['kind']=='OPERATOR_REPORTED_NOT_RERUN' and prov['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    assert m['release']=='0.6.7' and len(m['files'])==265 and r['status']=='PASS_GATE5E3' and r['hotfix']==1 and not r['errors'] and r['package']['registered_files']==265
    assert all((ROOT/x['path']).stat().st_size==x['bytes'] and hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files'])
    assert set(r['test_counts'])==set(r['tests']) and sum(r['test_counts'].values())==457 and all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(r['http'][k]['status']=='PASS_HTTP_G5E3' and r['http'][k]['checks_passed']==11 for k in ('sqlite','postgres'))
    return dict(status='PASS_UPSTREAM_FILES',unchanged_files=265,prior_status=r['status'],provenance=prov['kind'],prior_test_executions=457,prior_http_checks=22)

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--image-id');p.add_argument('--api-only',action='store_true');p.add_argument('--browser-path');p.add_argument('--out',default='evidence/local/gate5e4.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be under evidence/local')
    out.parent.mkdir(parents=True,exist_ok=True);pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None;errors=[];tests={};http={};asgi={};browser={};proof={}
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Dedicated test DSN required')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence '+type(e).__name__)
    if not errors:
        suites=[('gate5e3_sqlite','tests.unit.test_information',38,False)]
        if dsn:suites.append(('gate5e3_postgres','tests.unit.test_information',38,True))
        tests.update(execute_group(suites));tests.update(execute_group(suites,True))
        for k,m,n,pg in suites:
            t=tests[k]
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(k+' failed')
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            for dest,fn,status,n in [(http,http_run,'PASS_HTTP_G5E3',11),(asgi,asgi_run,'PASS_ASGI_G5E4',8)]:
                try:
                    r=fn(connection);dest[label]=r
                    if r['status']!=status or r['checks_passed']!=n:errors.append(status+' '+label)
                except Exception as e:errors.append(status+' '+label+' '+type(e).__name__)
            if not a.api_only:
                try:
                    from tools.browser_g5e4 import run
                    r=run(ROOT/'evidence/local'/('browser-g5e4-'+label),connection,a.browser_path);browser[label]=r
                    if r['status']!='PASS_BROWSER_G5E4' or r['checks_passed']!=13 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                except Exception as e:
                    browser[label]={'status':'FAIL_BROWSER_G5E4','error_type':type(e).__name__,'diagnostic':'BROWSER_ADMINISTRATOR_BLOCK' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e) else 'BROWSER_CHECK_FAILED'};errors.append('Browser '+label+' '+browser[label]['diagnostic'])
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(dsn and not a.api_only and all(browser.get(k,{}).get('status')=='PASS_BROWSER_G5E4' for k in ('sqlite','postgres')))
    r={'release':'0.6.8','gate':'5e4','status':'FAIL_GATE5E4' if errors else 'PASS_GATE5E4' if success else 'HOLD_BROWSER_POSTGRES_VALIDATION','full_gate_status':'HOLD_GATE5_OPERATIONAL_IMPORT_INDEPENDENT_EVALUATION_OS_ISOLATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'asgi':asgi,'browser':browser,'operator_image_id':a.image_id,'real_llm':'UPSTREAM_REPORTED_NOT_RERUN','gate4_manual_ux':'HOLD','synthetic_only':True,'errors':errors}
    out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='tests'},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
