"""G6d application security subset, not industrial acceptance."""
import argparse,json,os,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.benchmark_g6c import candidate_manifest
from tools.verify_gate6b2c import SUITES

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6d.json');p.add_argument('--targeted-only',action='store_true');p.add_argument('--postgres',action='store_true');p.add_argument('--image-id');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.8.0','gate':'6d','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'full_gate_status':'HOLD_RESERVED_COMPARATIVE_OS_ISOLATION_SUPPLY_CHAIN_POSTGRES_RECOVERY_INDUSTRIAL_VALIDATION','reserved_primary_runs_executed':0,'industrial_validation':False,'errors':errors,'runs':{},'scope':'SYNTHETIC_APPLICATION_SECURITY_SUBSET','operator_image_id':a.image_id}
    def run(label,suites,expected,env):
        pr=subprocess.run([sys.executable,'-m','unittest','-v',*suites],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=480);m=re.search(r'Ran (\d+) tests?',pr.stderr);n=int(m.group(1)) if m else 0;r['runs'][label]={'executed':n,'expected':expected,'exit_code':pr.returncode,'log':pr.stderr}
        if pr.returncode or n!=expected:errors.append(label+' failed or incomplete')
    try:
        if errors:raise ValueError('package integrity')
        old=json.loads((ROOT/'evidence/upstream/gate6c_manifest.json').read_text(encoding='utf-8'));cur={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']}
        if len(old['files'])!=375 or not all(cur.get(x['path'])==x for x in old['files']):raise ValueError('upstream changed')
        r['candidate']={'release':'0.7.8','manifest_sha256':candidate_manifest(),'upstream_files_unchanged':375}
        env=os.environ.copy();env.pop('REKOA_TEST_POSTGRES_DSN',None)
        suites=SUITES+['test_industrial_g6b2d','test_technical_memory_g6b2e','test_differentiation_g6b2f','test_benchmark_g6a','test_comparative_g6c','test_security_g6d']
        if a.targeted_only:run('sqlite_targeted',['tests.unit.test_security_g6d'],19,env)
        else:run('sqlite_consolidated',['tests.unit.'+x for x in suites],214,env)
        if a.postgres:
            if not os.getenv('REKOA_TEST_POSTGRES_DSN'):raise ValueError('dedicated test DSN required')
            run('postgres_targeted',['tests.unit.test_security_g6d.SecurityTests'],16,os.environ.copy())
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:300])
    r['status']='FAIL_GATE6D' if errors else ('PASS_GATE6D_TARGETED_ONLY' if a.targeted_only else 'PASS_GATE6D_APPLICATION_SUBSET');r['postgres_targeted']='PASS' if a.postgres and not errors else 'NOT_RUN' if not a.postgres else 'FAILED_OR_INCOMPLETE';r['not_validated']=['OS/network isolation and saturation','full dependency vulnerability scan/SBOM/signature','PostgreSQL backup/restore and RPO/RTO','live AI adversarial evaluation and failover','external audit anchoring','reserved comparative runs','industrial causal validation']
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps({**r,'runs':{k:{kk:vv for kk,vv in v.items() if kk!='log'} for k,v in r['runs'].items()}},indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
