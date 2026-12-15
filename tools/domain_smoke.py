"""Reproducible synthetic A/B/A trace, not the G2 decision benchmark."""
from packages.domain.incident import Actor, Registry, Incident, verify_event_chain
from packages.contracts.validation import read_json, require, canonical_digest, ContractError

def run(root):
    reg=Registry(root,read_json(root/'corpus/demo/corpus.json'))
    human=Actor('DEMO-AGENT',('R-A',),1,True,True)
    at='2026-12-04T09:00:00Z'; ref={'document_id':'DEMO-REPORT','version_id':'DEMO-REPORT-v1','section':'S1'}
    i=Incident(reg,'INC-DEMO-G1','Signalement fictif',human,at)
    rev=lambda:i.snapshot()['revision']
    i.begin(rev(),human,at); i.set_context(rev(),human,at,'DEMO-A','NORMAL','A')
    def observe(suffix,value):
        i.add_proposal(rev(),human,at,'P'+suffix,'C1',value,ref,at)
        i.confirm(rev(),human,at,'P'+suffix,'E'+suffix,'CONF'+suffix,'Revue humaine fictive')
    def point(label):
        x=i.diagnostic_input(human)
        return {'label':label,'revision':rev(),'context_ref':x['context']['context_ref'],'truth':i.truth('C1'),'input_digest':canonical_digest(x),'state':i.snapshot()['state']}
    observe('A',True); a=point('A')
    i.set_context(rev(),human,at,'DEMO-B','NORMAL','B'); b=point('B')
    i.set_context(rev(),human,at,'DEMO-A','NORMAL','A'); c=point('A_RESTORED_WITHOUT_EVIDENCE')
    observe('A2',True); d=point('A_RECONFIRMED')
    require([x['truth']['truth_state'] for x in (a,b,c,d)]==['TRUE','UNKNOWN','UNKNOWN','TRUE'],'ABA truth mismatch')
    require(len({x['input_digest'] for x in (a,b,c,d)})==4,'ABA digest reuse')
    before=i.snapshot()
    try: i.transition(rev(),human,at,'RESOLVED_VERIFIED')
    except ContractError: pass
    else: raise ContractError('protected transition accepted')
    require(i.snapshot()==before and verify_event_chain(before),'mutation on refusal or audit chain broken')
    return {'status':'PASS_DOMAIN_TRACE','synthetic_only':True,'points':[a,b,c,d],'protected_transition_rejected':True,'audit_chain_valid':True,'snapshot':before}
