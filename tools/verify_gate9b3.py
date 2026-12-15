"""Unified ASGI integration checks; browser, actual models and industrial validation separate."""
import argparse,json,sys,subprocess,re,shutil,os
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify

MODULES=['tests.unit.test_focus_g8b','tests.unit.test_integrated_g8c','tests.unit.test_natural_review','tests.unit.test_differentiation_g6b2f','tests.unit.test_security_g6d','tests.unit.test_safety_notice_g8d','tests.unit.test_industrial_g8e','tests.unit.test_escalation_g8f','tests.unit.test_equipment_g8g','tests.unit.test_demo_g9a','tests.unit.test_sessions_g9b','tests.unit.test_g9b_hotfix','tests.unit.test_admin_g9b2','tests.unit.test_open_g9b3','tests.unit.test_g9b3_model_probe']

def text(value):
    return value.decode('utf-8','replace') if isinstance(value,bytes) else (value or '')

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate9b3.json');p.add_argument('--timeout',type=int,default=1800,help='Seconds allowed for the 186 contract tests');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    if a.timeout<1:p.error('timeout must be positive')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);r={'release':'0.9.3','validation_revision':'hotfix1','gate':'9b3','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'scope':'ISOLATED_DEMO_ASGI_LOOPBACK_HTTP_AND_STATIC_CONTRACTS','backend':'SQLITE_FIXTURE','full_gate_status':'HOLD_BROWSER_REAL_MODELS_POSTGRES_RESERVED_SECURITY_INDUSTRIAL','browser':'NOT_RUN','real_model_inference_executed':False,'industrial_validation':False,'reserved_primary_runs_executed':0,'errors':errors}
    if not errors:
        env=dict(os.environ);env.pop('REKOA_TEST_POSTGRES_DSN',None)
        try:
            q=subprocess.run([sys.executable,'-m','unittest','-v',*MODULES],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=a.timeout)
            m=re.search(r'Ran (\d+) tests?',q.stderr);n=int(m.group(1)) if m else 0
            r['tests']={'executed':n,'expected':186,'exit_code':q.returncode,'timeout_seconds':a.timeout,'log':q.stderr}
            if q.returncode or n!=186:errors.append('TEST_FAILURE_OR_INCOMPLETE')
        except subprocess.TimeoutExpired as exc:
            r['tests']={'executed':None,'expected':186,'exit_code':None,'timeout_seconds':a.timeout,'status':'TIMEOUT','log':text(exc.stderr)};errors.append('TEST_TIMEOUT')
        node=shutil.which('node');r['javascript_syntax']='NOT_RUN_NODE_ABSENT'
        if node:
            z=subprocess.run([node,'--check',str(ROOT/'apps/pcm_9b3/pcm.js')],capture_output=True,text=True);r['javascript_syntax']='PASS' if z.returncode==0 else 'FAIL'
            if z.returncode:errors.append('JAVASCRIPT_SYNTAX')
        else:errors.append('JAVASCRIPT_CHECK_NOT_RUN')
    r['status']='FAIL_GATE9B3' if errors else 'PASS_GATE9B3_OPEN_DEMO_CONTRACTS';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps({**r,'tests':{k:v for k,v in r.get('tests',{}).items() if k!='log'}},indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
