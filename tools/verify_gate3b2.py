"""Run regressions and workspace tests. PostgreSQL is required for G3b2 acceptance."""
import argparse,hashlib,json,os,platform,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate3b1 import upstream as prior
from packages.contracts.validation import read_json,require
from tools.decision_smoke import run as decision_smoke

def upstream():
    earlier=prior(); folder=ROOT/'evidence/upstream'; m=read_json(folder/'gate3b1_manifest.json'); r=read_json(folder/'gate3b1_report.json'); p=read_json(folder/'gate3b1_provenance.json')
    require(p['kind']=='OPERATOR_REPORTED_NOT_RERUN' and p['report_sha256']==hashlib.sha256((folder/'gate3b1_report.json').read_bytes()).hexdigest(),'upstream report digest mismatch')
    require(m['release']=='0.4.1' and m['subgate']=='3b1' and len(m['files'])==96,'invalid parent manifest')
    require(r['status']=='PASS_GATE3B1' and r['postgres_status']=='PASS' and r['full_gate_status']=='HOLD_GATE3B2' and r['package']['registered_files']==96 and not r['errors'] and not r['package']['errors'],'parent did not pass')
    counts={'gate0':32,'gate1':47,'gate2':35,'gate3a_sqlite':29,'gate3b1_sqlite':32,'gate3a_postgres':29,'gate3b1_postgres':32}
    require(r['test_counts']==counts,'parent counts mismatch')
    require(all(r['tests'][k]['exit_code']==0 and r['tests'][k]['executed']==v and len(r['tests'][k]['outcomes'])==v and all(x['status']=='ok' for x in r['tests'][k]['outcomes']) for k,v in counts.items()),'parent test proof invalid')
    n=0
    for item in m['files']:
        f=(ROOT/item['path']).resolve(); require(f.is_relative_to(ROOT) and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==item['sha256'],'parent source changed: '+item['path']); n+=1
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':p['kind'],'gate3b1_status':r['status'],'unchanged_files':n,'earlier':earlier}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--out',default='evidence/local/gate3b2.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be in evidence/local')
    package=verify(ROOT,ROOT/'manifest.json'); errors=[]; tests={}; proof={}; dev={}; pg='NOT_RUN'; version=None
    def suite(key,module,count,postgres=False):
        t=execute(module,postgres); tests[key]=t; ok=t['exit_code']==0 and t['executed']==count and len(t['outcomes'])==count and all(x['status']=='ok' for x in t['outcomes']);
        if not ok:errors.append(key+' failed or wrong test count')
        return ok
    if package['errors'] or not (3,12)<=sys.version_info[:2]<(3,14):errors.append('package or Python version')
    else:
        try:proof=upstream()
        except Exception as exc:errors.append('upstream: '+str(exc))
        for key,module,count in [('gate0','test_contracts',32),('gate1','test_incident',47),('gate2','test_decision',35),('gate3a_sqlite','test_transactional',29),('gate3b1_sqlite','test_knowledge',32),('gate3b2_sqlite','test_workspace',33)]:suite(key,'tests.unit.'+module,count)
        try:
            t=decision_smoke(ROOT);dev={k:t[k] for k in ('status','development_passed','development_total','stale_decision_rejected','unproven_outcome_rejected','final_state')};require(dev['status']=='PASS_DECISION_TRACE' and dev['development_passed']==dev['development_total']==12 and dev['stale_decision_rejected'] and dev['unproven_outcome_rejected'],'decision trace invalid')
        except Exception:errors.append('decision trace failed')
        if a.postgres:
            pg='FAIL'
            try:
                import psycopg
                dsn=os.environ['REKOA_TEST_POSTGRES_DSN']
                with psycopg.connect(dsn,connect_timeout=5) as c:version=c.execute('SHOW server_version_num').fetchone()[0]
                require(160000<=int(version)<170000,'PostgreSQL 16 required'); aok=suite('gate3a_postgres','tests.unit.test_transactional',29,True);bok=suite('gate3b1_postgres','tests.unit.test_knowledge',32,True)
                cok=suite('gate3b2_postgres','tests.unit.test_workspace',33,True)
                if aok and bok and cok:pg='PASS'
            except Exception:errors.append('PostgreSQL connection/version/test initialization failed')
    final=verify(ROOT,ROOT/'manifest.json')
    if final['errors']:errors.append('final package integrity')
    status='FAIL_GATE3B2' if errors else 'PASS_GATE3B2' if pg=='PASS' else 'PASS_GATE3B2_LOCAL'; report={'release':'0.4.2','gate':'3b2','status':status,'full_gate_status':'FAIL_GATE3B2' if errors else 'PASS_GATE3' if pg=='PASS' else 'HOLD_POSTGRES_VALIDATION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'platform':platform.platform(),'package':final,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'development_trace':dev,'postgres_status':pg,'postgres_server_version_num':version,'synthetic_only':True,'deferred':['G4 user interface; synthetic directory/routing and restricted export, generic signed corpus import and real IT/identity integration remain deferred','G4 UI','G5 AI','G6 independent evaluation','G7 offline release and hardening'],'errors':errors}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:report[k] for k in ('release','gate','status','full_gate_status','package','test_counts','postgres_status','postgres_server_version_num','development_trace','errors')},indent=2));print('Report:',out);return 1 if errors else 0 if pg=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
