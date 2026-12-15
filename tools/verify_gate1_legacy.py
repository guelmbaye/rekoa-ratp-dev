"""Gate 1: frozen-package integrity, upstream report, tests, synthetic trace."""
import argparse,json,platform,sys,re,hashlib,unittest
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.verify_package import verify
from tools.verify_environment import run
from tools.domain_smoke import run as smoke
from packages.contracts.validation import read_json,require

# G0 contract/corpus/test/TypeScript artifacts must be byte-identical.
def upstream(root):
    folder=root/'evidence/upstream'; m=read_json(folder/'gate0_manifest.json'); r=read_json(folder/'gate0_report.json'); p=read_json(folder/'provenance.json')
    require(m['release']=='0.1.1' and m['gate']==0 and len(m['files'])==56,'unexpected upstream manifest')
    require(r['release']=='0.1.1' and r['full_gate_status']=='PASS_GATE0' and r['status']=='PASS_GATE0_CONTRACTS' and r['package']['status']=='PASS_PACKAGE' and r['package']['registered_files']==56 and not r['package']['errors'],'upstream package or gate not passed')
    require(r['tests']['executed']==32 and r['tests']['result']['exit_code']==0,'upstream tests not passed')
    e=r['environment']; w=e['checks']['web']; d=e['checks']['docker']; lock=e['lock']
    require(e['status']=='PASS_ENVIRONMENT' and w['status']=='PASS' and d['status']=='PASS','upstream environment not passed')
    require(all(w[k]['exit_code']==0 for k in ('npm_ci','tsc_version','typecheck')) and all(d[k]['exit_code']==0 for k in ('up','readiness','sql','cleanup')),'upstream command failed')
    require(d['internal_network'] is True and d['no_published_ports'] is True and d['running_image_id']==d['image_id']==lock['postgres_image_id'],'upstream local image/isolation mismatch')
    require(w['source_lock_sha256']==lock['source_npm_lock_sha256'] and w['derived_lock_sha256']==lock['derived_npm_lock_sha256'],'upstream lock mismatch')
    require(p['kind']=='OPERATOR_REPORTED' and p['source_release']=='0.1.1','unknown upstream provenance')
    preserved=[]
    for row in m['files']:
        name=row['path']
        if name.startswith(('packages/contracts/','corpus/','tests/','apps/web/')) or name=='docs/REKOA_Product_Baseline_v1.0.docx':
            f=(root/name).resolve(); require(f.is_relative_to(root) and f.is_file(),'missing baseline file'); require(hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'],'baseline altered: '+name); preserved.append(name)
    require(len(preserved)>0,'no upstream files checked')
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','unchanged_files':len(preserved),'gate0_full_status':r['full_gate_status']}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--gate',type=int,required=True,choices=[1]); p.add_argument('--root',default='.'); p.add_argument('--out',default='evidence/local/gate1.json'); a=p.parse_args()
    root=Path(a.root).resolve(); out=(root/a.out).resolve()
    if root!=Path(__file__).resolve().parents[1] or not out.is_relative_to(root/'evidence/local') or out.name=='domain_trace.json': p.error('root must be release directory; output must be under evidence/local/ and distinct from trace')
    integrity=verify(root,root/'manifest.json'); supported=(3,12)<=sys.version_info[:2]<(3,14)
    proof={'status':'NOT_RUN'}; tests={}; trace={'status':'NOT_RUN'}; errors=[]; counts={}
    if integrity['errors'] or not supported: errors.append('package integrity or Python version failed')
    else:
        try: proof=upstream(root)
        except Exception as exc: errors.append('upstream: '+str(exc))
        for label,module,expected in [('gate0','tests.unit.test_contracts',32),('gate1','tests.unit.test_incident',47)]:
            result=run([sys.executable,'-m','unittest',module,'-v'],root); match=re.search(r'Ran (\d+) tests?',result.get('stderr','')+result.get('stdout','')); count=int(match.group(1)) if match else 0
            tests[label]=result; counts[label]=count
            if result['exit_code']!=0 or count!=expected: errors.append(label+' tests failed or unexpected count')
        try:
            trace=smoke(root); path=root/'evidence/local/domain_trace.json'; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(trace,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        except Exception as exc: errors.append('trace: '+str(exc))
    final=verify(root,root/'manifest.json');
    if final['errors']: errors.append('final integrity failed')
    report={'release':'0.2.0','gate':1,'status':'PASS_GATE1' if not errors else 'FAIL_GATE1','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'platform':platform.platform(),'package':final,'upstream':proof,'test_counts':counts,'tests':tests,'domain_trace':{k:v for k,v in trace.items() if k!='snapshot'},'synthetic_only':True,'deferred':['G2 runtime authorization and outcome verification','G3 trusted identity, database, concurrency and persistent audit','G6 independent reserved benchmark','G7 offline deployment and full network validation'],'errors':errors}
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('release','gate','status','package','upstream','test_counts','domain_trace','errors')},indent=2)); print('Report:',out)
    return 1 if errors else 0
if __name__=='__main__': raise SystemExit(main())
