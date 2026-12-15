"""G4a acceptance: integrity, previous reported evidence, regression, real HTTP, browser."""
import argparse,hashlib,json,platform,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate3b2 import upstream
from tools.http_g4a import run as http_run

COUNTS={'gate0':32,'gate1':47,'gate2':35,'gate3a_sqlite':29,'gate3b1_sqlite':32,'gate3b2_sqlite':33,'gate3a_postgres':29,'gate3b1_postgres':32,'gate3b2_postgres':33}
MODULES=['test_contracts','test_incident','test_decision','test_transactional','test_knowledge','test_workspace']
def proof():
    f=ROOT/'evidence/upstream'; m=json.loads((f/'gate3b2_manifest.json').read_text()); rp=f/'gate3b2_report.json'; r=json.loads(rp.read_text()); p=json.loads((f/'gate3b2_provenance.json').read_text()); assert p['kind']=='OPERATOR_REPORTED_NOT_RERUN' and hashlib.sha256(rp.read_bytes()).hexdigest()==p['report_sha256'];assert r['release']=='0.4.2' and r['status']=='PASS_GATE3B2' and r['full_gate_status']=='PASS_GATE3' and r['postgres_status']=='PASS' and not r['errors'] and r['package']['registered_files']==107 and not r['package']['errors'];assert r['test_counts']==COUNTS
    for k,n in COUNTS.items():
        t=r['tests'][k];assert t['exit_code']==0 and t['executed']==n and len(t['outcomes'])==n and all(x['status']=='ok' for x in t['outcomes'])
    assert m['release']=='0.4.2' and len(m['files'])==107
    for item in m['files']:
        p=(ROOT/item['path']).resolve();assert p.is_relative_to(ROOT) and p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','unchanged_files':107,'gate3':'PASS_GATE3','postgres_tests_reported':94,'earlier':upstream()}
def main():
    p=argparse.ArgumentParser();p.add_argument('--browser',default=None);p.add_argument('--http-only',action='store_true');p.add_argument('--out',default='evidence/local/gate4a.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local');out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};prev={};http={};browser={'status':'NOT_RUN'};pkg=verify(ROOT,ROOT/'manifest.json')
    if pkg['errors']:errors.append('package integrity')
    else:
        try:prev=proof()
        except Exception as e:errors.append('upstream: '+str(e))
        for (k,n),module in zip(COUNTS.items(),MODULES):
            t=execute('tests.unit.'+module);tests[k]=t
            if t['exit_code']!=0 or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(k+' failed')
        try:http=http_run();assert http['checks_passed']==7
        except Exception as e:errors.append('HTTP: '+str(e))
        if not a.http_only and not errors:
            try:
                from tools.browser_g4a import run
                browser=run(out.parent/'browser-g4a',a.browser);assert browser['status']=='PASS_BROWSER_G4A' and browser['checks_passed']==15
            except Exception as e:browser={'status':'FAIL_OR_BLOCKED_BROWSER','error':str(e)}
    pkg=verify(ROOT,ROOT/'manifest.json');
    if pkg['errors']:errors.append('final integrity')
    status='FAIL_GATE4A' if errors else 'PASS_GATE4A' if browser['status']=='PASS_BROWSER_G4A' else 'HOLD_BROWSER_VALIDATION'
    report={'release':'0.5.0','hotfix':1,'gate':'4a','status':status,'full_gate_status':'HOLD_GATE4_COMPLETION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'package':pkg,'upstream':prev,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'browser':browser,'errors':errors,'synthetic_only':True,'deferred':['Next.js frontend','PostgreSQL browser E2E','full UX accessibility and zoom review','generic corpus import and production identity','G5–G7']}
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); print(json.dumps({k:report[k] for k in ('release','hotfix','gate','status','full_gate_status','package','test_counts','http','browser','errors')},indent=2));return 1 if errors else 0 if status=='PASS_GATE4A' else 2
if __name__=='__main__':raise SystemExit(main())
