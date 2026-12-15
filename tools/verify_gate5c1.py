"""No PASS from fixture outputs; real model and both stores mandatory."""
import argparse,hashlib,json,os,sys,subprocess,re
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5b2 import upstream as earlier
from tools.http_g5c1 import run
from packages.extraction.local_llm import LocalLLM

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate5b2_manifest.json').read_text());p=f/'gate5b2_report.json';r=json.loads(p.read_text());prov=json.loads((f/'gate5b2_provenance.json').read_text());assert prov['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest() and prov['kind']=='OPERATOR_REPORTED_NOT_RERUN'
    assert r['status']=='PASS_GATE5B2' and r['package']['registered_files']==197 and not r['errors'] and len(m['files'])==197 and r['semantic_model']['status']=='PASS_REAL_LOCAL_EMBEDDINGS' and r['postgres_vector']['status']=='PASS_EXTENSION_PROBE'
    assert all(r['browser'][k]['checks_passed']==28 and r['http'][k]['checks_passed']==11 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'))
    assert set(r['tests'])==set(r['test_counts']) and all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files']);return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate5b2':'PASS_GATE5B2','unchanged_files':197,'earlier':earlier()}

def execute_group(suites,postgres=False):
    env=dict(os.environ)
    if not postgres:env.pop('REKOA_TEST_POSTGRES_DSN',None)
    chosen=[(k,m,n) for k,m,n,pg in suites if pg==postgres]
    if not chosen:return {}
    print('Running '+('PostgreSQL' if postgres else 'local')+' suites',file=sys.stderr,flush=True)
    try:
        proc=subprocess.run([sys.executable,'-m','unittest',*[m for _,m,_ in chosen],'-v'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        output=proc.stdout+proc.stderr
        outcomes=[{'test':name,'status':status} for name,status in re.findall(r'^(test_\w+ \([^\n]+?\)) \.\.\. (ok|FAIL|ERROR|skipped[^\n]*)$',output,re.M)]
        match=re.search(r'Ran (\d+) tests?',output);total=int(match.group(1)) if match else 0
        valid=proc.returncode==0 and total==sum(n for _,_,n in chosen) and len(outcomes)==total
        result={}
        for k,m,n in chosen:
            rows=[x for x in outcomes if '('+m+'.' in x['test']]
            result[k]={'exit_code':0 if valid and len(rows)==n and all(x['status']=='ok' for x in rows) else 1,'executed':len(rows),'outcomes':rows}
        return result
    except subprocess.TimeoutExpired:return {k:{'exit_code':124,'executed':0,'outcomes':[]} for k,_,_ in chosen}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--timeout',type=int,default=180);p.add_argument('--image-id');p.add_argument('--out',default='evidence/local/gate5c1.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be under evidence/local')
    out.parent.mkdir(parents=True,exist_ok=True);errors=[];tests={};http={};real={};proof={};pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None;llm=None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Dedicated test DSN required')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence invalid: '+type(e).__name__)
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False),('gate5b2_local','tests.unit.test_pg_rank',16,False),('gate5c1_sqlite','tests.unit.test_extraction',32,False)]
        if dsn:suites.append(('gate5c1_postgres','tests.unit.test_extraction',32,True))
        tests.update(execute_group(suites));tests.update(execute_group(suites,True))
        for key,module,n,pg in suites:
            t=tests[key]
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        if a.llm_dir:
            try:llm=LocalLLM(a.llm_dir,a.threads,a.timeout)
            except Exception as e:errors.append('LLM lock or configuration: '+type(e).__name__)
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=run(connection);http[label]=r
                if r['status']!='PASS_HTTP_FIXTURE_G5C1' or r['checks_passed']!=6:errors.append('HTTP fixture '+label)
            except Exception as e:errors.append('HTTP fixture '+label+' '+type(e).__name__)
            if llm:
                try:
                    r=run(connection,llm);real[label]=r
                    if r['status']!='PASS_REAL_LOCAL_LLM_EXTRACTION' or r['checks_passed']!=6:errors.append('Real model '+label+' failed or abstained')
                except Exception as e:real[label]={'status':'FAIL_REAL_EXTRACTION','error_type':type(e).__name__};errors.append('Real model '+label+' failed')
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(dsn and llm and tests.get('gate5c1_postgres',{}).get('exit_code')==0 and all(real.get(k,{}).get('status')=='PASS_REAL_LOCAL_LLM_EXTRACTION' for k in ('sqlite','postgres')))
    status='FAIL_GATE5C1' if errors else 'PASS_GATE5C1' if success else 'HOLD_REAL_LLM_POSTGRES_VALIDATION'
    r={'release':'0.6.3','gate':'5c1','status':status,'full_gate_status':'HOLD_GATE5_HUMAN_CONFIRMATION_INGESTION_EVALUATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http_fixture':http,'real_llm':real,'llm_status':'PASS_REAL_LOCAL_LLM_EXTRACTION' if success and not errors else 'NOT_RUN' if not llm else 'PARTIAL_OR_FAILED','operator_image_id':a.image_id,'browser_status':'UPSTREAM_G5B2_REPORTED_NOT_RERUN','gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'deferred':['Human review and evidence persistence; no AI writes','Free-text multilingual extraction beyond explicit synthetic code clauses','Process sandbox and OS network isolation; model reload per preview','Independent quality and latency evaluation, signed ingestion, offline release']}
    out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream')},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
