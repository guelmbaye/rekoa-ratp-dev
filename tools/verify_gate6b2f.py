import argparse,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate6b2c import SUITES,EXPECTED
from tools.adaptive_g6b2c import History
from tools.industrial_g6b2d import history_mentions
from tools.differentiation_g6b2f import knowledge
from tools.compare_differentiation_g6b2f import compare

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6b2f.json');p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be in evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);count=0;tests={};up={};hist={'status':'NOT_LOADED'}
    try:
        old=json.loads((ROOT/'evidence/upstream/gate6b2e_manifest.json').read_text(encoding='utf-8'));current={r['path']:r for r in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']};assert len(old['files'])==353 and all(current.get(r['path'])==r for r in old['files']);up={'unchanged_files':353,'operator_reported_tests':129,'kind':'OPERATOR_REPORTED_NOT_RERUN_IN_FIELD'}
        if errors:raise ValueError('package integrity')
        proc=subprocess.run([sys.executable,'-m','unittest','-v',*['tests.unit.'+s for s in SUITES+['test_industrial_g6b2d','test_technical_memory_g6b2e','test_differentiation_g6b2f']]],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240)
        m=re.search(r'Ran (\d+) tests?',proc.stderr);count=int(m.group(1)) if m else 0;tests={'executed':count,'exit_code':proc.returncode,'stderr':proc.stderr};assert count==156 and proc.returncode==0,'test suite failed'
        if a.require_october_export and not a.outage_csv:raise ValueError('CSV required')
        if a.outage_csv:
            h=History(a.outage_csv);hist=h.summary();hist['matches_reported_october_sha256']=hist['input_sha256']==EXPECTED
            if a.require_october_export:
                assert hist['matches_reported_october_sha256'],'CSV digest mismatch'
                assert (hist['unique_rows'],hist['candidate_episode_count'],hist['possible_recurrence_count'])==(9874,3013,525),'reported count mismatch'
            hist['technical_mentions']=history_mentions(h);assert hist['technical_mentions']['episodes']==hist['candidate_episode_count'];assert hist['technical_mentions']['verified_repairs']==0
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:500])
    d,digest=knowledge();r={'release':'0.7.8','gate':'6b2f','status':'FAIL_GATE6B2F' if errors else 'PASS_GATE6B2F_REPORT_DIFFERENTIATION','full_gate_status':'HOLD_RESERVED_COMPARATIVE_SECURITY_BROWSER_POSTGRES_CAUSAL_VALIDATION','package':pkg,'upstream':up,'tests':tests,'knowledge':{'version':d['version'],'sha256':digest,'patterns':len(d['patterns']),'domains':len(d['domains']),'questions':len(d['questions']),'sources':len(d['sources']),'causal_validation':False,'operational_authorization':False},'history':hist,'development_comparison':compare(),'reserved_primary_runs_executed':0,'industrial_validation':False,'technical_memory':{'kind':'ATTRIBUTED_REPORTS_ONLY','persistent_backend_tested':'sqlite-test','governance':'SIMULATED_PUBLICATION','g2_evidence':False,'browser_verified':False},'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','development_comparison')}|{'tests_executed':count,'development_comparison':{k:v for k,v in r['development_comparison'].items() if k!='cases_detail'}},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
