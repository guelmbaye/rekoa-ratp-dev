"""Unified ASGI integration checks; browser, actual models and industrial validation separate."""
import argparse,json,sys,subprocess,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate8d.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.8.7','gate':'8d','package':pkg,'scope':'SAVED_SAFETY_NOTICE_ASGI_AND_STATIC_CONTRACTS','full_gate_status':'HOLD_BROWSER_REAL_MODELS_POSTGRES_RESERVED_SECURITY_INDUSTRIAL','browser':'NOT_RUN','real_model_inference_executed':False,'industrial_validation':False,'reserved_primary_runs_executed':0,'errors':errors}
    if not errors:
        q=subprocess.run([sys.executable,'-m','unittest','-v','tests.unit.test_focus_g8b','tests.unit.test_integrated_g8c','tests.unit.test_natural_review','tests.unit.test_differentiation_g6b2f','tests.unit.test_security_g6d','tests.unit.test_safety_notice_g8d'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300);m=re.search(r'Ran (\d+) tests?',q.stderr);n=int(m.group(1)) if m else 0;r['tests']={'executed':n,'expected':92,'exit_code':q.returncode,'log':q.stderr};
        if q.returncode or n!=92:errors.append('TEST_FAILURE_OR_INCOMPLETE')
        node=shutil.which('node');r['javascript_syntax']='NOT_RUN_NODE_ABSENT'
        if node:
            z=subprocess.run([node,'--check',str(ROOT/'apps/pcm_8d/pcm.js')],capture_output=True,text=True);r['javascript_syntax']='PASS' if z.returncode==0 else 'FAIL'
            if z.returncode:errors.append('JAVASCRIPT_SYNTAX')
    r['status']='FAIL_GATE8D' if errors else 'PASS_GATE8D_SAFETY_NOTICE_CONTRACTS';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps({**r,'tests':{k:v for k,v in r.get('tests',{}).items() if k!='log'}},indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
