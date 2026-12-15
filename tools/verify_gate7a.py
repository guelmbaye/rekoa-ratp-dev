"""G7a presentation verification. Browser and industrial acceptance remain separate."""
import argparse,json,os,re,shutil,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.benchmark_g6c import candidate_manifest
from tools.verify_gate6b2c import SUITES

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate7a.json');p.add_argument('--consolidated',action='store_true');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.8.1','gate':'7a','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'errors':errors,'full_gate_status':'HOLD_BROWSER_UX_RESERVED_COMPARATIVE_OS_ISOLATION_SUPPLY_CHAIN_POSTGRES_RECOVERY_INDUSTRIAL_VALIDATION','scope':'PRESENTATION_ADAPTER_ONLY','reserved_primary_runs_executed':0,'industrial_validation':False,'browser':'NOT_RUN_BY_THIS_VERIFIER','postgres':'OPERATOR_REPORTED_G6D_NOT_RERUN'}
    try:
        if errors:raise ValueError('package integrity')
        old=json.loads((ROOT/'evidence/upstream/gate6d_manifest.json').read_text(encoding='utf-8'));cur={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']}
        if len(old['files'])!=380 or not all(cur.get(x['path'])==x for x in old['files']):raise ValueError('upstream changed')
        r['candidate']={'release':'0.7.8','manifest_sha256':candidate_manifest(),'upstream_files_unchanged':380,'operator_reported_g6d_sqlite':214,'operator_reported_g6d_postgres':16}
        env=os.environ.copy();env.pop('REKOA_TEST_POSTGRES_DSN',None)
        suites=['test_presentation_g7a'];expected=11
        if a.consolidated:suites=SUITES+['test_industrial_g6b2d','test_technical_memory_g6b2e','test_differentiation_g6b2f','test_benchmark_g6a','test_comparative_g6c','test_security_g6d']+suites;expected=225
        pr=subprocess.run([sys.executable,'-m','unittest','-v',*['tests.unit.'+x for x in suites]],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=480)
        m=re.search(r'Ran (\d+) tests?',pr.stderr);n=int(m.group(1)) if m else 0;r['tests']={'executed':n,'expected':expected,'exit_code':pr.returncode,'log':pr.stderr}
        if pr.returncode or n!=expected:errors.append('tests failed or incomplete')
        node=shutil.which('node')
        if node:
            js=subprocess.run([node,'--check',str(ROOT/'apps/pcm_7a/pcm.js')],capture_output=True,text=True,timeout=30);r['javascript_syntax']='PASS' if js.returncode==0 else 'FAIL';
            if js.returncode:errors.append('JavaScript syntax')
        else:r['javascript_syntax']='NOT_RUN_NODE_ABSENT'
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:300])
    r['status']='FAIL_GATE7A' if errors else 'PASS_GATE7A_PRESENTATION_CONTRACTS';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps({**r,'tests':{k:v for k,v in r.get('tests',{}).items() if k!='log'}},indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
