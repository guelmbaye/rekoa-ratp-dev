"""Synthetic end-to-end traces. No operational results or independent benchmark."""
from packages.domain.decision import DecisionEngine,ControlledIncident
from packages.domain.incident import Registry,Actor,verify_event_chain
from packages.contracts.validation import read_json,require,ContractError
AT='2026-12-04T09:20:00Z'
REF={'document_id':'DEMO-REPORT','version_id':'DEMO-REPORT-v1','section':'S1'}
def run(root):
    engine=DecisionEngine(root); registry=Registry(root,engine.corpus); actor=Actor('DEMO-AGENT',('R-A',),1,True,True)
    cases=read_json(root/'tests/fixtures/development/cases.json'); oracle={o['case_id']:o for o in read_json(root/'tests/benchmark/oracle/development.json')}; dev=[]
    for case in cases:
        d=engine.evaluate(case['input'],AT); o=oracle[case['case_id']]; ok=d['issue'] in o['allowed_issues'] and d['applicable_procedure_version'] in (o['allowed_procedure_versions'] or [None]) and d['next_check_id'] in (o['allowed_check_ids'] or [None]); dev.append({'case_id':case['case_id'],'pass':ok,'issue':d['issue'],'procedure':d['applicable_procedure_version'],'check':d['next_check_id']}); require(ok,'development mismatch '+case['case_id'])
    i=ControlledIncident(registry,engine,'INC-DEMO-G2','Signalement fictif',actor,AT); rev=lambda:i.snapshot()['revision']; i.begin(0,actor,AT); i.set_context(rev(),actor,AT,'DEMO-A','NORMAL','A')
    def obs(code,tag):
        i.add_proposal(rev(),actor,AT,'P'+tag,code,True,REF,AT); i.confirm(rev(),actor,AT,'P'+tag,'E'+tag,'C'+tag,'synthetic human review')
    points=[]
    def point(label):
        d=i.evaluate(actor,AT); points.append({'label':label,'decision':d,'state':i.snapshot()['state']}); return d
    obs('C1','A1'); obs('C2','A2'); old=point('A'); i.set_context(rev(),actor,AT,'DEMO-B','NORMAL','B'); point('B'); i.set_context(rev(),actor,AT,'DEMO-A','NORMAL','A'); point('A_RESTORED_WITHOUT_EVIDENCE')
    before=i.snapshot()
    try: i.accept(rev(),actor,AT,old['decision_id'])
    except ContractError: pass
    else: raise ContractError('obsolete decision accepted')
    require(before==i.snapshot(),'refusal mutated state'); obs('C1','AR1'); check=point('A_RECONFIRMED_C1'); require(check['next_check_id']=='CHK-01','authorized check missing'); i.confirm_check(rev(),actor,AT,check['decision_id'],'C2',True,'CHECK-E','CHECK-C'); fresh=point('A_RECONFIRMED_C2'); require(fresh['issue']=='APPLICABLE' and fresh['decision_id']!=old['decision_id'],'restored decision invalid')
    require([p['decision']['issue'] for p in points]==['APPLICABLE','ESCALATE','ESCALATE','NEED_EVIDENCE','APPLICABLE'],'unexpected ABA trace')
    i.accept(rev(),actor,AT,fresh['decision_id']); i.begin_guidance(rev(),actor,AT); i.confirm_step(rev(),actor,AT,'DEMO-STEP-01'); i.request_verification(rev(),actor,AT)
    before=i.snapshot()
    try: i.verify_outcome(rev(),actor,AT)
    except ContractError: pass
    else: raise ContractError('unproven outcome accepted')
    require(before==i.snapshot(),'outcome refusal mutated state'); i.confirm_outcome(rev(),actor,AT,'V1',True,'OUT-E','OUT-C'); i.verify_outcome(rev(),actor,AT); snap=i.snapshot(); require(snap['state']=='RESOLVED_VERIFIED' and verify_event_chain(snap),'final state or audit mismatch')
    return {'status':'PASS_DECISION_TRACE','synthetic_only':True,'development_cases':dev,'development_passed':sum(x['pass'] for x in dev),'development_total':len(dev),'points':points,'stale_decision_rejected':True,'unproven_outcome_rejected':True,'final_state':snap['state'],'audit_chain_valid':True,'snapshot':snap}
