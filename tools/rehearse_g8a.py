"""Rehearse the actual G7a API with a new temporary database. No real intervention."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_g8a import preflight
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed,PathRunner
from apps.api.pcm_8a import create_pcm_app
from packages.application.technical_memory_diff import seed_publication
from fastapi.testclient import TestClient

def run(history):
    checks=[];results=[];start=time.perf_counter()
    def passed(name,ok):
        if not ok:raise AssertionError(name)
        checks.append(name)
    with demo() as (s,t):
        app=create_pcm_app(s,history);seed_publication(app.state.information,t);token=seed(s,app,t)
        with TestClient(app) as c:
            passed('authentication_required',c.get('/workspace/incidents').status_code==401)
            p=PathRunner(c,token,'LAB-01');rows=p.call('/workspace/incidents')['incidents'];passed('initial_dashboard_data',len(rows)==4 and sum(x['state']=='RESOLVED_VERIFIED' for x in rows)==1)
            path='/maintenance/incidents/LAB-01';q=p.call(path+'/qualification?revision=0');passed('adaptive_start',q['next']['kind']=='BEGIN')
            h=p.call(path+'/history?revision=0');passed('external_history_informational',h['not_authorization'] and h['verified_repairs']==0 and h['status']==history.summary()['status'])
            b={'revision':0,'family':'ELEVATOR','observations':[{'id':'O'+str(i),'question':k,'value':v,'origin':'DOCUMENT_REPORT','reference':'Compte rendu fictif de répétition'} for i,(k,v) in enumerate([('safety','ABSENT_REPORTED'),('door','PRESENT'),('stop','ABSENT_REPORTED'),('level','ABSENT_REPORTED'),('obstruction','PRESENT')])]}
            a=p.call(path+'/technical-review',b);passed('technical_profile_not_cause',not a['cause_confirmed'] and not a['operational_authorization'] and any(x['id']=='DOOR_OBSTRUCTION' and x['status']=='SUPPORTED_BY_REPORT' for x in a['differentiation']['patterns']))
            p.call(path+'/technical-memory',dict(b,binding=a['binding'],expected_head=a['head'],reason='Répétition de démonstration'),201)
            passed('memory_no_operational_evidence',not p.call('/workspace/incidents/LAB-01/evidence')['evidence'])
            p.qualify();passed('memory_invalidated_on_revision',not p.call(path+'/technical-memory?revision='+str(p.rev))['records'][0]['current']);p.obs('C1');p.check();passed('next_authorized_check',True);p.guide();r=p.cmd('outcomes',409,decision_id=p.decision);passed('closure_without_proof_refused',r['code']=='OUTCOME_NOT_VERIFIED');p.outcome();passed('verified_simulated_outcome',p.read()['state']=='RESOLVED_VERIFIED');results.append({'case':'LAB-01','state':'RESOLVED_VERIFIED','http_calls':len(p.trace)})
            p=PathRunner(c,token,'LAB-02');p.qualify();p.obs('C1');p.check();old=p.evaluate('APPLICABLE');p.ctx('DEMO-B','B');p.evaluate('ESCALATE');p.ctx();p.evaluate('ESCALATE');r=p.cmd('accept',409,decision_id=old['decision_id']);passed('aba_stale_decision_refused',r['code']=='STALE_DECISION');p.obs('C1');p.check();new=p.evaluate('APPLICABLE');passed('new_context_new_decision',new['decision_id']!=old['decision_id']);results.append({'case':'LAB-02','state':p.read()['state'],'http_calls':len(p.trace)})
            p=PathRunner(c,token,'LAB-03');p.cmd('begin');d=p.evaluate('ESCALATE');p.cmd('escalations',decision_id=d['decision_id']);path='/workspace/incidents/LAB-03';pr=p.call(path+'/transfer-preview',{'expected_revision':p.rev,'target_role':'R-A'});passed('prepared_not_transmitted',p.read()['state']=='QUALIFYING');r=p.call(path+'/transfer',{'expected_revision':p.rev,'target_role':'R-A','dossier_digest':pr['dossier_digest'],'attested':True});passed('manual_transfer_simulated',r['transfer_status']=='DEMO_MANUAL_ATTESTATION');passed('escalation_not_resolution',p.read()['state']=='ESCALATED');results.append({'case':'LAB-03','state':'ESCALATED','http_calls':len(p.trace)})
            rows=p.call('/workspace/incidents')['incidents'];passed('final_dashboard_data',len(rows)==4 and sum(x['state']=='RESOLVED_VERIFIED' for x in rows)==2 and sum(x['state']=='ESCALATED' for x in rows)==1)
    return {'status':'PASS_GATE8A_DEMO_REHEARSAL','release':'0.8.3','scope':'ASGI_HTTP_SYNTHETIC_REHEARSAL','checks':checks,'checks_passed':len(checks),'cases':results,'history':history.summary(),'elapsed_seconds':round(time.perf_counter()-start,3),'browser':'NOT_RUN','industrial_validation':False,'real_model_inference_executed':False,'reserved_primary_runs_executed':0}

def main():
    p=argparse.ArgumentParser();p.add_argument('--outage-csv');p.add_argument('--require-october-export',action='store_true');p.add_argument('--out',default='evidence/local/gate8a_rehearsal.json');a=p.parse_args();out=(ROOT/a.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be evidence/local')
    try:pre,h=preflight(csv=a.outage_csv,require_october=a.require_october_export);r=run(h);r['package']=pre['package']
    except Exception as e:r={'status':'FAIL_GATE8A_DEMO_REHEARSAL','error':type(e).__name__+': '+str(e)[:300]}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2,ensure_ascii=False));return int(r['status'].startswith('FAIL'))
if __name__=='__main__':raise SystemExit(main())
