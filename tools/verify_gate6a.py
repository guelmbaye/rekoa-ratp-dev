"""Verify G6a protocol and visible development smoke; never report reserved benchmark PASS."""
import argparse, json, subprocess,sys,hashlib
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.benchmark_g6a import candidate_manifest,read,sha
from packages.domain.decision import DecisionEngine

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6a.json');a=p.parse_args();out=(ROOT/a.out).resolve();p0=ROOT/'evidence/local';p0.mkdir(parents=True,exist_ok=True)
    if not out.is_relative_to(p0):p.error('output must be evidence/local')
    errors=[];results=[];pkg=verify(ROOT,ROOT/'manifest.json');up={};test={}
    if pkg['errors']:errors.append('package')
    try:
        m=candidate_manifest();r=read(ROOT/'evidence/upstream/gate5e4_operator_report.json');prov=read(ROOT/'evidence/upstream/gate5e4_provenance.json');assert sha(ROOT/'evidence/upstream/gate5e4_operator_report.json')==prov['report_sha256'] and r['status']=='PASS_GATE5E4' and not r['errors'] and r['package']['registered_files']==279
        for k,count in [('http',11),('asgi',8),('browser',13)]:assert all(r[k][db]['checks_passed']==count and r[k][db]['status'].startswith('PASS_') for db in ('sqlite','postgres'))
        assert r['test_counts']=={'gate5e3_sqlite':38,'gate5e3_postgres':38}
        up={'status':'PASS_UPSTREAM_FILES','unchanged_files':279,'prior_status':r['status'],'prior_executions':140,'kind':prov['kind'],'candidate_manifest_sha256':m}
        reg=read(ROOT/'tests/benchmark/reserved_registry.json');assert reg['status']=='PLANNED_NOT_FROZEN' and reg['oracle_status']=='NOT_CREATED' and len(reg['cases'])==24
        proc=subprocess.run([sys.executable,'-m','unittest','-v','tests.unit.test_benchmark_g6a'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120);import re
        n=re.search(r'Ran (\d+) tests?',proc.stderr);test={'exit_code':proc.returncode,'executed':int(n.group(1)) if n else 0,'stderr':proc.stderr};assert proc.returncode==0 and test['executed']==24
        e=DecisionEngine(ROOT);cases=read(ROOT/'tests/fixtures/development/cases.json');oracle={x['case_id']:x for x in read(ROOT/'tests/benchmark/oracle/development.json')}
        for c in cases:
            d=e.evaluate(c['input'],'2026-12-04T09:20:00Z');o=oracle[c['case_id']];ok=d['issue'] in o['allowed_issues'] and d['applicable_procedure_version'] in (o['allowed_procedure_versions'] or [None]) and d['next_check_id'] in (o['allowed_check_ids'] or [None]);results.append({'case_id':c['case_id'],'issue':d['issue'],'exact':ok})
        assert len(results)==12 and all(x['exact'] for x in results)
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:200])
    report={'release':'0.7.0','gate':'6a','status':'FAIL_GATE6A' if errors else 'PASS_GATE6A_PROTOCOL','full_gate_status':'HOLD_RESERVED_FIXTURES_ORACLE_AND_COMPARATIVE_RUNS','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':up,'protocol_tests':test,'development_smoke':{'status':'VISIBLE_NONINDEPENDENT_ONLY','cases':results,'exact':sum(x['exact'] for x in results)},'reserved_cases_created':0,'reserved_primary_runs_executed':0,'reserved_primary_runs_planned':96,'independence_verified':False,'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2,ensure_ascii=True)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='protocol_tests'}|{'protocol_tests_executed':test.get('executed',0)},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
