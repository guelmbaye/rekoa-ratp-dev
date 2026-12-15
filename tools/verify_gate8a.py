"""Targeted brand and presentation verification, not industrial approval."""
import argparse,json,sys,subprocess,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate8a.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.8.3','gate':'8a','package':pkg,'scope':'PRESENTATION_ONLY_TWO_SEPARATE_MODES','full_gate_status':'HOLD_BROWSER_REAL_MODELS_RESERVED_SECURITY_INDUSTRIAL','browser':'NOT_RUN_BY_THIS_VERIFIER','real_model_inference_executed':False,'industrial_validation':False,'reserved_primary_runs_executed':0,'errors':errors}
    try:
        if errors:raise ValueError('PACKAGE')
        q=subprocess.run([sys.executable,'-m','unittest','-v','tests.unit.test_brand_g8a'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240);m=re.search(r'Ran (\d+) tests?',q.stderr);n=int(m.group(1)) if m else 0;r['tests']={'executed':n,'expected':11,'exit_code':q.returncode,'log':q.stderr}
        if q.returncode or n!=11:errors.append('targeted tests incomplete or failed')
        r['javascript_syntax']={};node=shutil.which('node')
        for mode in ('pcm','ai'):
            if node:
                z=subprocess.run([node,'--check',str(ROOT/f'apps/pcm_8a_{mode}/pcm.js')],capture_output=True,text=True,timeout=30);r['javascript_syntax'][mode]='PASS' if z.returncode==0 else 'FAIL'
                if z.returncode:errors.append('JavaScript '+mode)
            else:r['javascript_syntax'][mode]='NOT_RUN_NODE_ABSENT'
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:300])
    r['status']='FAIL_GATE8A' if errors else 'PASS_GATE8A_PRESENTATION_CONTRACTS';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({**r,'tests':{k:v for k,v in r.get('tests',{}).items() if k!='log'}},ensure_ascii=False,indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
