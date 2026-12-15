import argparse,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.benchmark_g6c import candidate_manifest,schedule
from tools.compare_checkpoint_g6c import compare
from tools.compare_differentiation_g6b2f import compare as diff
from tools.verify_gate6b2c import SUITES

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6c.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.7.9','gate':'6c','full_gate_status':'HOLD_RESERVED_COMPARATIVE_EXECUTION_SECURITY_POSTGRES_INDUSTRIAL_VALIDATION','package':pkg,'reserved_primary_runs_executed':0,'reserved_primary_runs_planned':96,'default_total_runs_planned':len(schedule({'nondeterministic':['A1','A3']})),'independence_verified':False,'industrial_validation':False,'errors':errors}
    try:
        if errors:raise ValueError('package')
        r['candidate']={'release':'0.7.8','unchanged_files':367,'manifest_sha256':candidate_manifest()}
        suites=SUITES+['test_industrial_g6b2d','test_technical_memory_g6b2e','test_differentiation_g6b2f','test_benchmark_g6a','test_comparative_g6c']
        proc=subprocess.run([sys.executable,'-m','unittest','-v',*['tests.unit.'+s for s in suites]],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240);m=re.search(r'Ran (\d+) tests?',proc.stderr);r['tests_executed']=int(m.group(1)) if m else 0;r['test_log']=proc.stderr
        if proc.returncode or r['tests_executed']!=195:raise ValueError('test suite failed')
        r['development_checkpoint_comparison']=compare();r['development_question_comparison']=diff()
        if r['development_checkpoint_comparison']['A3_exact']!=12:raise ValueError('checkpoint regression')
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:300])
    r['status']='FAIL_GATE6C_READINESS' if errors else 'PASS_GATE6C_CAMPAIGN_READINESS';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:({kk:vv for kk,vv in v.items() if kk not in ('rows','cases_detail')} if k.startswith('development_') else v) for k,v in r.items() if k!='test_log'},indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
