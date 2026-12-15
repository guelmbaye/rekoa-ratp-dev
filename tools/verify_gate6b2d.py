import argparse,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate6b2c import SUITES,EXPECTED
from tools.adaptive_g6b2c import History
from tools.industrial_g6b2d import history_mentions,knowledge

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6b2d.json');p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be in evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);count=0;tests={};up={};hist={'status':'NOT_LOADED'}
    try:
        old=json.loads((ROOT/'evidence/upstream/gate6b2c_manifest.json').read_text(encoding='utf-8'));current={r['path']:r for r in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']};assert len(old['files'])==331 and all(current.get(r['path'])==r for r in old['files']);up={'unchanged_files':331,'operator_reported_tests':80,'operator_reported_browser_checks':10,'kind':'OPERATOR_REPORTED_NOT_RERUN_BROWSER'}
        if errors:raise ValueError('package integrity')
        proc=subprocess.run([sys.executable,'-m','unittest','-v',*['tests.unit.'+s for s in SUITES+['test_industrial_g6b2d']]],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240)
        m=re.search(r'Ran (\d+) tests?',proc.stderr);count=int(m.group(1)) if m else 0;tests={'executed':count,'exit_code':proc.returncode,'stderr':proc.stderr};assert count==105 and proc.returncode==0,'test suite failed'
        if a.require_october_export and not a.outage_csv:raise ValueError('CSV required')
        if a.outage_csv:
            h=History(a.outage_csv);hist=h.summary();hist['matches_reported_october_sha256']=hist['input_sha256']==EXPECTED
            if a.require_october_export:
                assert hist['matches_reported_october_sha256'],'CSV digest mismatch'
                assert (hist['unique_rows'],hist['candidate_episode_count'],hist['possible_recurrence_count'])==(9874,3013,525),'reported count mismatch'
            hist['technical_mentions']=history_mentions(h);assert hist['technical_mentions']['episodes']==hist['candidate_episode_count'];assert hist['technical_mentions']['verified_repairs']==0
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:500])
    d,digest=knowledge();r={'release':'0.7.6','gate':'6b2d','status':'FAIL_GATE6B2D' if errors else 'PASS_GATE6B2D_TECHNICAL_DRAFT','full_gate_status':'HOLD_COMPARATIVE_SECURITY_BROWSER_POSTGRES_GOVERNED_TECHNICAL_KNOWLEDGE','package':pkg,'upstream':up,'tests':tests,'knowledge':{'version':d['version'],'sha256':digest,'domains':len(d['domains']),'questions':len(d['questions']),'sources':len(d['sources']),'causal_validation':False,'operational_authorization':False},'history':hist,'reserved_primary_runs_executed':0,'industrial_validation':False,'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='tests'}|{'tests_executed':count},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
