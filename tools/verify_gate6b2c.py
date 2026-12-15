import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.adaptive_g6b2c import History
EXPECTED='bdaa514f2d8ea09925fa1114f8b04e1d509e7fb82822773db279623d110221ba'
SUITES=['test_public_g6b0','test_public_g6b1','test_historical_replay_g6b2a','test_maintenance_g6b2b','test_adaptive_g6b2c']
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='evidence/local/gate6b2c.json');p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');errors=list(pkg['errors']);count=0;tests={};up={};hist={'status':'NOT_LOADED'}
    try:
        old=json.loads((ROOT/'evidence/upstream/gate6b2b_manifest.json').read_text(encoding='utf-8'));current={r['path']:r for r in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']};assert len(old['files'])==320 and all(current.get(r['path'])==r for r in old['files']);up={'unchanged_files':320,'operator_reported_tests':55}
        if errors:raise ValueError('package integrity')
        proc=subprocess.run([sys.executable,'-m','unittest','-v',*['tests.unit.'+s for s in SUITES]],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240)
        m=re.search(r'Ran (\d+) tests?',proc.stderr);count=int(m.group(1)) if m else 0;tests={'executed':count,'exit_code':proc.returncode,'stderr':proc.stderr};assert count==80 and proc.returncode==0
        if a.require_october_export and not a.outage_csv:raise ValueError('CSV required')
        if a.outage_csv:
            h=History(a.outage_csv);hist=h.summary();hist['matches_reported_october_sha256']=hist['input_sha256']==EXPECTED
            if a.require_october_export:
                assert hist['matches_reported_october_sha256'],'CSV digest mismatch'
                assert (hist['unique_rows'],hist['candidate_episode_count'],hist['possible_recurrence_count'])==(9874,3013,525),'reported count mismatch'
            episodes=h.data['candidate_episodes'];assert episodes,'no candidate episodes'
            e=episodes[0];r=h.search(e['equipment']);assert r['matches']>=1 and all(x['equipment']==e['equipment'] and not x['resolution_verified'] and not x['operational_authorization'] for x in r['episodes']);hist['exact_equipment_probe']='PASS';hist['sample_equipment']=e['equipment'];hist['sample_matches']=r['matches'];hist['reason_probe']='NOT_APPLICABLE'
            example=next((x for x in episodes if x['reported_reasons']),None)
            if example:
                from tools.adaptive_g6b2c import words
                token=next(iter(sorted(words(example['reported_reasons'][0]))),None)
                if token and len(token)<=160:
                    r=h.search(reason=token);assert r['matches']>=1 and all(not x['resolution_verified'] for x in r['episodes']);hist['reason_probe']='PASS';hist['sample_reason_token']=token;hist['reason_matches']=r['matches']
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:500])
    r={'release':'0.7.5','gate':'6b2c','status':'FAIL_GATE6B2C' if errors else 'PASS_GATE6B2C_QUALIFICATION','full_gate_status':'HOLD_COMPARATIVE_SECURITY_BROWSER_POSTGRES_INDUSTRIAL_KNOWLEDGE','package':pkg,'upstream':up,'tests':tests,'history':hist,'reserved_primary_runs_executed':0,'industrial_validation':False,'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=True)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='tests'}|{'tests_executed':count},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
