"""Gate 1 aggregate. Trusted actor grants are supplied by an adapter, not by AI.
No public API, persistence, check authorization or industrial actions at this gate.
Each successful command increments revision once; rejected commands leave it unchanged.
"""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from packages.contracts.validation import validate, require, canonical_digest, ContractError
from packages.contracts.corpus import validate_corpus

class State(str, Enum):
    OPEN='OPEN'
    QUALIFYING='QUALIFYING'
    PROCEDURE_APPLICABLE='PROCEDURE_APPLICABLE'
    IN_PROGRESS='IN_PROGRESS'
    ESCALATED='ESCALATED'
    PENDING_VERIFICATION='PENDING_VERIFICATION'
    RESOLVED_VERIFIED='RESOLVED_VERIFIED'
    CLOSED_UNVERIFIED='CLOSED_UNVERIFIED'
    RECURRENT='RECURRENT'

@dataclass(frozen=True)
class Actor:
    actor_id: str
    roles: tuple[str,...]
    entitlement_revision: int
    human: bool
    can_confirm: bool=False

class Registry:
    def __init__(self,root,corpus):
        self._data=deepcopy(validate_corpus(root,deepcopy(corpus)))
    @property
    def corpus_version(self): return self._data['corpus_version']
    @property
    def policy_version(self): return self._data['policy_version']
    def asset(self,asset_id):
        if asset_id=='UNKNOWN': return {'asset_id':'UNKNOWN','revision':0,'family':'F-UNK'}
        matches=[a for a in self._data['assets'] if a['asset_id']==asset_id]
        require(len(matches)==1,'unknown exact asset ID')
        return deepcopy(matches[0])
    def candidates(self,text):
        require(type(text) is str and bool(text.strip()),'empty equipment query')
        q=text.strip().casefold()
        return sorted(a['asset_id'] for a in self._data['assets'] if q in {x.casefold() for x in [a['asset_id'],*a['aliases']]})
    def source(self,ref):
        validate('SourceRef',ref)
        matches=[s for s in self._data['sources'] if s['version_id']==ref['version_id'] and s['document_id']==ref['document_id'] and ref['section'] in s['sections']]
        require(len(matches)==1,'unresolved source')
        return matches[0]['sha256']
    def actor(self,actor,confirm=False):
        require(isinstance(actor,Actor) and type(actor.human) is bool and type(actor.can_confirm) is bool,'invalid actor')
        require(type(actor.actor_id) is str and bool(actor.actor_id.strip()) and type(actor.entitlement_revision) is int and actor.entitlement_revision>=0,'invalid actor identity or revision')
        require(type(actor.roles) is tuple and all(type(r) is str for r in actor.roles) and len(set(actor.roles))==len(actor.roles) and set(actor.roles)<=set(self._data['roles']),'unknown or duplicate role')
        if confirm: require(actor.human and actor.can_confirm and bool(actor.roles),'human confirmation grant required')


def stamp(value):
    # Reuse G0 strict datetime format through a small existing contract.
    require(type(value) is str,'timestamp required')
    import re
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})',value) is not None,'timestamp with timezone required')
    try: return datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError as e: raise ContractError('invalid timestamp') from e

def text(value):
    require(type(value) is str and bool(value.strip()),'nonempty text required'); return value

class Incident:
    def __init__(self,registry,incident_id,report,actor,at):
        registry.actor(actor); require(actor.human,'human report origin required'); stamp(at)
        self._registry=registry
        self._state={'incident_id':text(incident_id),'state':State.OPEN.value,'revision':0,'report':{'text':text(report),'actor_id':actor.actor_id,'received_at':at},'asset_id':'UNKNOWN','asset_revision':0,'context':{'mode':'UNKNOWN','scope':'UNKNOWN','context_ref':f'{incident_id}:CTX:0'},'evidence':[],'provenance':{},'confirmations':[],'hypotheses':[],'events':[]}
        self._record(self._state,'OPENED',actor,at,{'report_digest':canonical_digest(self._state['report'])},advance=False)
    def snapshot(self): return deepcopy(self._state)
    def _start(self,expected,actor,at,confirm=False):
        self._registry.actor(actor,confirm); stamp(at)
        require(type(expected) is int and expected==self._state['revision'],'STALE_REVISION')
        require(stamp(at)>=stamp(self._state['events'][-1]['at']),'nonmonotonic event time')
        return self.snapshot()
    def _record(self,s,kind,actor,at,payload,advance=True):
        if advance: s['revision']+=1
        event={'event_type':kind,'revision':s['revision'],'actor_id':actor.actor_id,'entitlement_revision':actor.entitlement_revision,'at':at,'payload':deepcopy(payload),'previous_digest':s['events'][-1]['digest'] if s['events'] else None}
        event['digest']=canonical_digest(event); s['events'].append(event); self._state=s
    def _qualifying(self,s): require(s['state']==State.QUALIFYING.value,'qualification required')
    def begin(self,expected,actor,at):
        s=self._start(expected,actor,at,True); require(s['state']==State.OPEN.value,'invalid transition'); s['state']=State.QUALIFYING.value; self._record(s,'QUALIFICATION_STARTED',actor,at,{})
    def set_context(self,expected,actor,at,asset_id,mode,scope):
        s=self._start(expected,actor,at,True); self._qualifying(s); a=self._registry.asset(asset_id); text(mode); text(scope)
        old=s['context']['context_ref']; s['asset_id']=a['asset_id']; s['asset_revision']=a['revision']; s['context']={'mode':mode,'scope':scope,'context_ref':f"{s['incident_id']}:CTX:{expected+1}"}
        self._record(s,'CONTEXT_CONFIRMED',actor,at,{'prior_context_ref':old,'asset_id':asset_id,'asset_revision':a['revision'],'context':s['context']})
    def _evidence(self,s,eid):
        matches=[e for e in s['evidence'] if e['evidence_id']==eid]; require(len(matches)==1,'unknown evidence'); return matches[0]
    def add_proposal(self,expected,actor,at,evidence_id,code,value,source_ref,observed_at,unit=None,assertion_type='REPORTED',parent_id=None,model_ref=None):
        s=self._start(expected,actor,at); self._qualifying(s)
        require(assertion_type in ('REPORTED','EXTRACTED'),'cannot directly create confirmed evidence or authority')
        require(not any(e['evidence_id']==evidence_id for e in s['evidence']),'duplicate evidence ID')
        require(stamp(observed_at)<=stamp(at),'observation after recording')
        if assertion_type=='REPORTED': require(actor.human and parent_id is None and model_ref is None,'reported evidence must originate with human')
        else:
            text(model_ref); parent=self._evidence(s,parent_id); require(parent['assertion_type']=='REPORTED' and parent['status']=='ACTIVE' and parent['context_ref']==s['context']['context_ref'],'extraction requires current reported parent')
        source_hash=self._registry.source(source_ref)
        e={'evidence_id':evidence_id,'assertion_type':assertion_type,'code':code,'value':value,'unit':unit,'source_ref':deepcopy(source_ref),'observed_at':observed_at,'recorded_at':at,'status':'ACTIVE','supersedes_id':None,'context_ref':s['context']['context_ref'],'actor_id':actor.actor_id}
        validate('Evidence',e); s['evidence'].append(e); s['provenance'][evidence_id]={'source_sha256':source_hash,'parent_id':parent_id,'model_ref':model_ref,'report_digest':canonical_digest(s['report'])}
        self._record(s,'EVIDENCE_PROPOSED',actor,at,{'evidence':e,'provenance':s['provenance'][evidence_id]})
    def confirm(self,expected,actor,at,proposal_id,evidence_id,event_id,reason,supersedes_id=None):
        s=self._start(expected,actor,at,True); self._qualifying(s); p=self._evidence(s,proposal_id)
        require(p['assertion_type'] in ('REPORTED','EXTRACTED') and p['status']=='ACTIVE' and p['context_ref']==s['context']['context_ref'],'proposal not current')
        require(not any(v['parent_id']==proposal_id and self._evidence(s,k)['assertion_type']=='EXTRACTED' for k,v in s['provenance'].items()),'reported extraction parent is provenance only')
        if p['assertion_type']=='EXTRACTED':
            parent=self._evidence(s,s['provenance'][proposal_id]['parent_id']); require(parent['status']=='ACTIVE','reported parent no longer active')
        require(not any(e['evidence_id']==evidence_id for e in s['evidence']),'duplicate evidence ID')
        require(not any(e['event_id']==event_id for e in s['confirmations']),'duplicate confirmation ID')
        require(not any(v['parent_id']==proposal_id and self._evidence(s,k)['assertion_type']=='CONFIRMED' for k,v in s['provenance'].items()),'proposal already confirmed')
        if supersedes_id is not None:
            old=self._evidence(s,supersedes_id); require(old['assertion_type']=='CONFIRMED' and old['status']=='ACTIVE' and old['code']==p['code'] and old['context_ref']==p['context_ref'],'invalid correction target'); old['status']='SUPERSEDED'
        e=deepcopy(p); e.update(evidence_id=evidence_id,assertion_type='CONFIRMED',actor_id=actor.actor_id,recorded_at=at,supersedes_id=supersedes_id)
        validate('Evidence',e)
        event={'event_id':event_id,'incident_id':s['incident_id'],'expected_revision':expected,'decision_id':None,'check_id':None,'evidence_id':evidence_id,'observation_code':e['code'],'value':e['value'],'source':deepcopy(e['source_ref']),'actor_id':actor.actor_id,'entitlement_revision':actor.entitlement_revision,'confirmed_at':at,'status':'CONFIRMED','reason':text(reason)}
        validate('ConfirmationEvent',event); s['evidence'].append(e); s['confirmations'].append(event); s['provenance'][evidence_id]={'source_sha256':self._registry.source(e['source_ref']),'parent_id':proposal_id,'model_ref':None,'report_digest':canonical_digest(s['report'])}
        self._record(s,'EVIDENCE_CONFIRMED',actor,at,{'evidence':e,'confirmation':event,'provenance':s['provenance'][evidence_id]})
    def reject_proposal(self,expected,actor,at,proposal_id,reason):
        s=self._start(expected,actor,at,True); self._qualifying(s); e=self._evidence(s,proposal_id)
        require(e['assertion_type'] in ('REPORTED','EXTRACTED') and e['status']=='ACTIVE' and e['context_ref']==s['context']['context_ref'],'not a current proposal')
        require(not any(v['parent_id']==proposal_id and self._evidence(s,k)['assertion_type']=='EXTRACTED' for k,v in s['provenance'].items()),'reported extraction parent is provenance only')
        require(not any(v['parent_id']==proposal_id and self._evidence(s,k)['assertion_type']=='CONFIRMED' for k,v in s['provenance'].items()),'confirmed proposal cannot be rejected; correct or withdraw confirmation')
        require(not any(v['parent_id']==proposal_id and self._evidence(s,k)['status']=='ACTIVE' for k,v in s['provenance'].items()),'active derived evidence exists')
        e['status']='REJECTED'; self._record(s,'PROPOSAL_REJECTED',actor,at,{'evidence_id':proposal_id,'reason':text(reason)})
    def withdraw_confirmation(self,expected,actor,at,evidence_id,reason):
        s=self._start(expected,actor,at,True); self._qualifying(s); e=self._evidence(s,evidence_id)
        require(e['assertion_type']=='CONFIRMED' and e['status']=='ACTIVE' and e['context_ref']==s['context']['context_ref'],'not a current confirmation')
        e['status']='REJECTED'; self._record(s,'CONFIRMATION_WITHDRAWN',actor,at,{'evidence_id':evidence_id,'reason':text(reason)})
    def _active(self):
        s=self._state; return [e for e in s['evidence'] if e['assertion_type']=='CONFIRMED' and e['status']=='ACTIVE' and e['context_ref']==s['context']['context_ref']]
    def truth(self,code):
        text(code); rows=[e for e in self._active() if e['code']==code]
        # null means unknown, not false. Contradictory known values or units fail closed.
        known=[e for e in rows if e['value'] is not None]; values={canonical_digest([e['value'],e['unit']]) for e in known}
        state='CONFLICT' if len(values)>1 else 'UNKNOWN'
        if len(values)==1 and type(known[0]['value']) is bool and known[0]['unit'] is None: state='TRUE' if known[0]['value'] else 'FALSE'
        return {'truth_state':state,'evidence_ids':[e['evidence_id'] for e in rows]}
    def record_hypothesis(self,expected,actor,at,assessment):
        s=self._start(expected,actor,at); self._qualifying(s); validate('HypothesisAssessment',assessment)
        require(all(eid in {e['evidence_id'] for e in self._active()} for eid in assessment['evidence_ids']),'hypothesis references noncurrent evidence')
        for ref in assessment['rule_refs']: self._registry.source(ref)
        row={'assessment':deepcopy(assessment),'evaluated_revision':expected,'actor_id':actor.actor_id,'at':at}; s['hypotheses'].append(row); self._record(s,'HYPOTHESIS_RECORDED',actor,at,row)
    def diagnostic_input(self,actor):
        self._registry.actor(actor,True); s=self._state; self._qualifying(s)
        result={'incident_id':s['incident_id'],'revision':s['revision'],'corpus_version':self._registry.corpus_version,'policy_version':self._registry.policy_version,'entitlement_revision':actor.entitlement_revision,'asset_revision':s['asset_revision'],'asset_id':s['asset_id'],'confirmed_observations':deepcopy(self._active()),'context':deepcopy(s['context']),'actor_id':actor.actor_id,'role_snapshot':list(actor.roles)}
        return validate('DiagnosticInput',result)
    def transition(self,expected,actor,at,target):
        # No caller-supplied decision can unlock a protected state before G2.
        if target==State.QUALIFYING.value: return self.begin(expected,actor,at)
        raise ContractError('protected transition deferred to G2/G3; no operational authority in G1')

def verify_event_chain(snapshot):
    previous=None
    for i,event in enumerate(snapshot['events']):
        row=deepcopy(event); digest=row.pop('digest',None)
        if row['previous_digest']!=previous or row['revision']!=i or canonical_digest(row)!=digest: return False
        previous=digest
    return bool(snapshot['events']) and snapshot['revision']==len(snapshot['events'])-1
