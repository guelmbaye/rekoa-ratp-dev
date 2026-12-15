"""G3a verification: required PostgreSQL execution for a full G3a pass.
No automatic install, no network calls other than explicit local test DSN.
"""
import argparse, hashlib, json, os, platform, re, subprocess, sys
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.verify_package import verify
from tools.verify_gate import upstream as earlier_upstream
from packages.contracts.validation import read_json,require
from tools.decision_smoke import run as decision_smoke

ROOT=Path(__file__).resolve().parents[1]
def upstream(root):
    previous=earlier_upstream(root); folder=root/'evidence/upstream'; m=read_json(folder/'gate2_manifest.json'); r=read_json(folder/'gate2_report.json'); require(m['release']=='0.3.0' and m['gate']==2 and len(m['files'])==70,'invalid G2 manifest'); require(r['release']=='0.3.0' and r['gate']==2 and r['status']=='PASS_GATE2' and not r['errors'],'invalid G2 report'); require(r['package']['status']=='PASS_PACKAGE' and r['package']['registered_files']==70 and not r['package']['errors'],'invalid G2 integrity'); require(r['test_counts']=={'gate0':32,'gate1':47,'gate2':35} and all(r['tests'][k]['exit_code']==0 for k in r['test_counts']),'invalid G2 tests'); t=r['decision_trace']; require(t['status']=='PASS_DECISION_TRACE' and t['development_passed']==t['development_total']==12 and t['final_state']=='RESOLVED_VERIFIED' and t['stale_decision_rejected'] and t['unproven_outcome_rejected'],'invalid G2 trace')
    count=0
    for entry in m['files']:
        if entry['path'] in ('README.md','pyproject.toml'): continue
        f=(root/entry['path']).resolve(); require(f.is_relative_to(root) and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==entry['sha256'],'G2 source changed: '+entry['path']); count+=1
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate2_status':r['status'],'gate2_unchanged_files':count,'earlier':previous}
def execute(module,postgres=False):
    env=dict(os.environ)
    if not postgres: env.pop('REKOA_TEST_POSTGRES_DSN',None)
    try:
        p=subprocess.run([sys.executable,'-m','unittest',module,'-v'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        # Do not write raw DB exception diagnostics containing connection strings.
        output=p.stdout+p.stderr; count=re.search(r'Ran (\d+) tests?',output); names=re.findall(r'^(test_\w+ \([^\n]+?\)) \.\.\. (ok|FAIL|ERROR|skipped[^\n]*)$',output,re.M)
        return {'exit_code':p.returncode,'executed':int(count.group(1)) if count else 0,'outcomes':[{'test':n,'status':s} for n,s in names]}
    except subprocess.TimeoutExpired: return {'exit_code':124,'executed':0,'outcomes':[]}
def main():
    p=argparse.ArgumentParser(); p.add_argument('--postgres',action='store_true'); p.add_argument('--out',default='evidence/local/gate3a.json'); a=p.parse_args(); out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'): p.error('output must be in evidence/local')
    integrity=verify(ROOT,ROOT/'manifest.json'); errors=[]; tests={}; proof={}; dev={}; pg='NOT_RUN'; pg_version=None
    if integrity['errors'] or not (3,12)<=sys.version_info[:2]<(3,14): errors.append('package or Python version')
    else:
        try: proof=upstream(ROOT)
        except Exception as exc: errors.append('upstream: '+str(exc))
        for name,module,count in [('gate0','tests.unit.test_contracts',32),('gate1','tests.unit.test_incident',47),('gate2','tests.unit.test_decision',35),('gate3a_sqlite','tests.unit.test_transactional',29)]:
            result=execute(module); tests[name]=result
            if result['exit_code']!=0 or result['executed']!=count or len(result['outcomes'])!=count or any(x['status']!='ok' for x in result['outcomes']): errors.append(name+' failed or wrong test count')
        try:
            t=decision_smoke(ROOT); dev={k:t[k] for k in ('status','development_passed','development_total','stale_decision_rejected','unproven_outcome_rejected','final_state')}
        except Exception: errors.append('decision trace failed')
        if a.postgres:
            dsn=os.environ.get('REKOA_TEST_POSTGRES_DSN'); pg='FAIL'
            if not dsn: errors.append('REKOA_TEST_POSTGRES_DSN missing')
            else:
                try:
                    import psycopg
                    with psycopg.connect(dsn,connect_timeout=5) as c: pg_version=c.execute('SHOW server_version_num').fetchone()[0]
                    require(160000<=int(pg_version)<170000,'PostgreSQL 16 required')
                    r=execute('tests.unit.test_transactional',True); tests['gate3a_postgres']=r
                    if r['exit_code']!=0 or r['executed']!=29 or len(r['outcomes'])!=29 or any(x['status']!='ok' for x in r['outcomes']): errors.append('PostgreSQL tests failed')
                    else: pg='PASS'
                except Exception: errors.append('PostgreSQL connection/version/test initialization failed')
    final=verify(ROOT,ROOT/'manifest.json');
    if final['errors']: errors.append('final package integrity')
    status='FAIL_GATE3A' if errors else 'PASS_GATE3A' if pg=='PASS' else 'PASS_GATE3A_LOCAL'
    report={'release':'0.4.0','gate':'3a','status':status,'full_gate_status':'HOLD_GATE3B_PUBLICATION' if status=='PASS_GATE3A' else 'HOLD_POSTGRES_VALIDATION' if status=='PASS_GATE3A_LOCAL' else 'FAIL_GATE3A','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'platform':platform.platform(),'package':final,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'development_trace':dev,'postgres_status':pg,'postgres_server_version_num':pg_version,'synthetic_only':True,'deferred':['G3b document version approval/publication and manifest activation, expanded object/document READ permissions, evidence views/search, controlled exports and transfer confirmation','G4 UI','G6 adversarial review','G7 offline release, dependency hashes, TLS/IT controls'],'errors':errors}
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); print(json.dumps({k:report[k] for k in ('release','gate','status','full_gate_status','package','test_counts','postgres_status','postgres_server_version_num','development_trace','errors')},indent=2)); print('Report:',out); return 1 if errors else 0 if pg=='PASS' else 2
if __name__=='__main__': raise SystemExit(main())
