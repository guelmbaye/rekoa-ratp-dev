"""G2: frozen integrity, reported upstream, regression and actual decision trace."""
import argparse,json,platform,sys,re,hashlib
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.verify_package import verify
from tools.verify_environment import run
from tools.verify_gate1_legacy import upstream as gate0_upstream
from tools.domain_smoke import run as domain_smoke
from tools.decision_smoke import run as smoke
from packages.contracts.validation import read_json,require

def upstream(root):
    g0=gate0_upstream(root); folder=root/'evidence/upstream'; m=read_json(folder/'gate1_manifest.json'); r=read_json(folder/'gate1_report.json'); p=read_json(folder/'gate1_provenance.json'); require(m['release']=='0.2.0' and m['gate']==1 and len(m['files'])==63,'G1 manifest mismatch'); require(r['release']=='0.2.0' and r['gate']==1 and r['status']=='PASS_GATE1' and not r['errors'],'G1 report invalid'); require(r['package']['status']=='PASS_PACKAGE' and r['package']['registered_files']==63 and not r['package']['errors'],'G1 package invalid'); require(r['test_counts']=={'gate0':32,'gate1':47} and all(r['tests'][k]['exit_code']==0 for k in ('gate0','gate1')),'G1 tests invalid'); require(r['domain_trace']['status']=='PASS_DOMAIN_TRACE' and r['domain_trace']['audit_chain_valid'] and r['domain_trace']['protected_transition_rejected'],'G1 domain trace invalid'); require(p['kind']=='OPERATOR_REPORTED_NOT_RERUN','G1 provenance invalid'); preserved=[]
    for row in m['files']:
        name=row['path']
        if name in ('README.md','pyproject.toml','tools/verify_gate.py'): continue
        f=(root/name).resolve(); require(f.is_relative_to(root) and f.is_file(),'missing G1 file '+name); require(hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'],'G1 file changed '+name); preserved.append(name)
    return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','gate0':g0,'gate1_status':r['status'],'gate1_unchanged_files':len(preserved),'provenance':p['kind']}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--gate',type=int,required=True,choices=[2]); p.add_argument('--root',default='.'); p.add_argument('--out',default='evidence/local/gate2.json'); a=p.parse_args(); root=Path(a.root).resolve(); out=(root/a.out).resolve()
    if root!=Path(__file__).resolve().parents[1] or not out.is_relative_to(root/'evidence/local') or out.name in ('decision_trace.json','domain_trace.json'): p.error('invalid root/output')
    integrity=verify(root,root/'manifest.json'); errors=[]; counts={}; tests={}; proof={'status':'NOT_RUN'}; trace={'status':'NOT_RUN'}; domain={'status':'NOT_RUN'}
    if integrity['errors'] or not (3,12)<=sys.version_info[:2]<(3,14): errors.append('package integrity or Python version failed')
    else:
        try: proof=upstream(root)
        except Exception as exc: errors.append('upstream: '+str(exc))
        for label,module,expected in [('gate0','tests.unit.test_contracts',32),('gate1','tests.unit.test_incident',47),('gate2','tests.unit.test_decision',35)]:
            result=run([sys.executable,'-m','unittest',module,'-v'],root); match=re.search(r'Ran (\d+) tests?',result.get('stderr','')+result.get('stdout','')); counts[label]=int(match.group(1)) if match else 0; tests[label]=result
            if result['exit_code']!=0 or counts[label]!=expected: errors.append(label+' tests failed or unexpected count')
        for name,fn in [('domain_trace',domain_smoke),('decision_trace',smoke)]:
            try:
                result=fn(root); path=root/'evidence/local'/f'{name}.json'; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); summary={k:v for k,v in result.items() if k!='snapshot'}
                if name=='domain_trace': domain=summary
                else: trace=summary
            except Exception as exc: errors.append(name+': '+str(exc))
    final=verify(root,root/'manifest.json');
    if final['errors']: errors.append('final integrity failed')
    report={'release':'0.3.0','gate':2,'status':'PASS_GATE2' if not errors else 'FAIL_GATE2','timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'platform':platform.platform(),'package':final,'upstream':proof,'test_counts':counts,'tests':tests,'domain_trace':domain,'decision_trace':trace,'synthetic_only':True,'deferred':['G3 trusted identity, persistence, concurrency, separate grants and persistent audit','G4 PCM UI','G5 local AI','G6 independent reserved benchmark','G7 industrial offline release'],'errors':errors}
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); print(json.dumps({**{k:report[k] for k in ('release','gate','status','package','upstream','test_counts','errors')},'development_passed':trace.get('development_passed'),'development_total':trace.get('development_total'),'trace_status':trace['status'],'final_state':trace.get('final_state'),'stale_decision_rejected':trace.get('stale_decision_rejected'),'unproven_outcome_rejected':trace.get('unproven_outcome_rejected')},indent=2)); print('Report:',out); return 1 if errors else 0
if __name__=='__main__': raise SystemExit(main())
