"""Run explicit local or live-PostgreSQL regression; never silently substitute backends."""
import argparse, json, os, sys, unittest
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify

LIVE_PREFIX='unit.test_pg_rank_live.'

def flatten(suite):
    for test in suite:
        if isinstance(test,unittest.TestSuite):yield from flatten(test)
        else:yield test

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',required=True,choices=['local','postgres']);p.add_argument('--out');a=p.parse_args()
    out=(ROOT/(a.out or f'evidence/local/regression_{a.mode}.json')).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json');r={'release':'0.8.10','validation_revision':'initial','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'mode':a.mode,'postgres_live':'NOT_RUN','industrial_validation':False,'errors':list(pkg['errors'])}
    def finish(status,code):
        r['status']=status;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2));return code
    if r['errors']:return finish('FAIL_PACKAGE',1)
    if a.mode=='local':os.environ.pop('REKOA_TEST_POSTGRES_DSN',None)
    elif not os.getenv('REKOA_TEST_POSTGRES_DSN'):
        r['errors'].append('REKOA_TEST_POSTGRES_DSN_REQUIRED');return finish('BLOCKED_POSTGRES_CONFIGURATION',2)
    loader=unittest.TestLoader();all_tests=list(flatten(loader.discover(str(ROOT/'tests'),top_level_dir=str(ROOT/'tests'))))
    live=[t for t in all_tests if t.id().startswith(LIVE_PREFIX)]
    other=[t for t in all_tests if not t.id().startswith(LIVE_PREFIX)]
    r['discovered']=len(all_tests);r['live_tests_discovered']=len(live);r['local_tests_discovered']=len(other)
    if loader.errors or (len(other),len(live))!=(757,13):
        r['errors'].append('DISCOVERY_MISMATCH');return finish('FAIL_REGRESSION_DISCOVERY',1)
    chosen=other if a.mode=='local' else live
    r['excluded_by_scope']=len(all_tests)-len(chosen)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(chosen))
    r.update(executed=result.testsRun,expected=len(chosen),failures=len(result.failures),test_errors=len(result.errors),skipped=len(result.skipped),expected_failures=len(result.expectedFailures),unexpected_successes=len(result.unexpectedSuccesses))
    ok=result.wasSuccessful() and result.testsRun==len(chosen) and not result.skipped and not result.expectedFailures
    if a.mode=='postgres':r['postgres_live']='PASS' if ok else 'FAIL'
    if not ok:r['errors'].append('TEST_FAILURE_OR_INCOMPLETE')
    return finish(('PASS_LOCAL_REGRESSION' if a.mode=='local' else 'PASS_POSTGRES_LIVE_REGRESSION') if ok else 'FAIL_REGRESSION',int(not ok))
if __name__=='__main__':raise SystemExit(main())
