"""Isolated real-model probe; no DB, browser, or comparison dataset execution."""
import argparse,json,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate5e2 import probe
from packages.extraction.local_llm import LocalLLM,persistent_launch
from packages.extraction.persistent import safe_error

def runtime_probe():
    code="import os,sys,json; print(json.dumps({'pid':os.getpid(),'prefix_matches':os.path.normcase(os.path.realpath(sys.prefix))==os.path.normcase(os.path.realpath(sys.argv[1])),'executable_matches':os.path.normcase(os.path.abspath(sys.executable))==os.path.normcase(os.path.abspath(sys.argv[2]))}))"
    command,env=persistent_launch(['-c',code,sys.prefix,sys.executable],LocalLLM.environment())
    with subprocess.Popen(command,env=env,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as child:
        try:out,err=child.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            child.kill();child.communicate();raise ValueError('RUNTIME_PROBE_FAILED') from None
        if child.returncode:raise ValueError('RUNTIME_PROBE_FAILED')
        d=json.loads(out)
        report={'status':'PASS_RUNTIME_BINDING' if d['pid']==child.pid and d['prefix_matches'] is True and d['executable_matches'] is True else 'FAIL_RUNTIME_BINDING','popen_pid':child.pid,'worker_pid':d['pid'],'prefix_matches':d['prefix_matches'],'executable_matches':d['executable_matches'],'direct_base_launch':command[0]!=sys.executable}
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument('--llm-dir');p.add_argument('--runtime-only',action='store_true');p.add_argument('--threads',type=int,default=2);p.add_argument('--timeout',type=int,default=180);a=p.parse_args()
    if not a.runtime_only and not a.llm_dir:p.error('--llm-dir required unless --runtime-only')
    package=verify(ROOT,ROOT/'manifest.json');llm=None;runtime=None
    if package['errors']:
        print(json.dumps(package,indent=2));return 1
    try:
        runtime=runtime_probe()
        if a.runtime_only:
            print(json.dumps({'hotfix':2,**runtime},indent=2));return 0 if runtime['status']=='PASS_RUNTIME_BINDING' else 1
        if runtime['status']!='PASS_RUNTIME_BINDING':raise ValueError('RUNTIME_PROBE_FAILED')
        llm=LocalLLM(a.llm_dir,a.threads,a.timeout,persistent=True)
        result=probe(llm)
    except Exception as e:result={'status':'FAIL_REAL_PERSISTENT_WORKER','diagnostic':safe_error(e)}
    finally:
        if llm:llm.close()
    print(json.dumps({'hotfix':2,'runtime':runtime,**result},indent=2))
    return 0 if result['status']=='PASS_REAL_PERSISTENT_WORKER' else 1
if __name__=='__main__':raise SystemExit(main())
