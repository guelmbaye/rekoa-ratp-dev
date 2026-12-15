"""Verify training workspace and prior documentary regression; not reserved benchmark."""
import argparse,json,sys,subprocess,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.maintenance_g6b2b import run

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6b2b.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);tests={};paths={};up={}
    try:
        old=json.loads((ROOT/'evidence/upstream/gate6b2a_manifest.json').read_text(encoding='utf-8'))
        current={r['path']:r for r in json.loads((ROOT/'manifest.json').read_text())['files']}
        assert len(old['files'])==308 and all(current.get(r['path'])==r for r in old['files']);up={'unchanged_files':308,'operator_reported_tests':38,'not_rerun_in_this_field':True}
        if errors:raise ValueError('package integrity')
        proc=subprocess.run([sys.executable,'-m','unittest','-v','tests.unit.test_public_g6b0','tests.unit.test_public_g6b1','tests.unit.test_historical_replay_g6b2a','tests.unit.test_maintenance_g6b2b'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
        m=re.search(r'Ran (\d+) tests?',proc.stderr);tests={'executed':int(m.group(1)) if m else 0,'exit_code':proc.returncode,'stderr':proc.stderr};assert tests['executed']==55 and proc.returncode==0
        paths=run();assert paths['checks_passed']==12 and paths['status']=='PASS_TRAINING_PATHS'
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:500])
    r={'release':'0.7.4','gate':'6b2b','status':'FAIL_GATE6B2B' if errors else 'PASS_GATE6B2B_TRAINING','full_gate_status':'HOLD_REAL_DATA_COMPARATIVE_SECURITY_BROWSER_POSTGRES','package':pkg,'upstream':up,'tests':tests,'training_paths':paths,'reserved_primary_runs_executed':0,'raw_external_rows_evaluated':0,'independence_verified':False,'industrial_validation':False,'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','training_paths')}|{'tests_executed':tests.get('executed',0),'training_checks':paths.get('checks_passed',0)},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
