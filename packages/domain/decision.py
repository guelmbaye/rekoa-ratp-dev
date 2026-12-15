"""G2 synthetic documentary policy. No external tools or industrial commands.
Pure evaluation accepts trusted snapshots only; ControlledIncident supplies them.
Never expose a caller-provided snapshot as an authorization API.
"""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from packages.contracts.validation import validate, require, read_json, canonical_digest, ContractError
from packages.contracts.corpus import validate_corpus
from packages.domain.incident import Incident, State, stamp, text


def truth(rows, code):
    values=[e for e in rows if e['code']==code and e['value'] is not None and e['assertion_type']=='CONFIRMED']
    signatures={canonical_digest([e['value'],e['unit']]) for e in values}
    state='UNKNOWN'
    if len(signatures)>1: state='CONFLICT'
    elif values and type(values[0]['value']) is bool and values[0]['unit'] is None: state='TRUE' if values[0]['value'] else 'FALSE'
    return state,[e['evidence_id'] for e in values]

class DecisionEngine:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.corpus=self._load()
        self.digest=canonical_digest(self.corpus)
    def _load(self): return validate_corpus(self.root,read_json(self.root/'corpus/demo/corpus.json'))
    def current(self):
        require(canonical_digest(self.corpus)==self.digest and canonical_digest(self._load())==self.digest,'CORPUS_CHANGED_RELOAD_REQUIRED')
    def evaluate(self,x,at,completed=()):
        self.current(); validate('DiagnosticInput',x); now=stamp(at); c=self.corpus
        require(x['corpus_version']==c['corpus_version'] and x['policy_version']==c['policy_version'],'STALE_CORPUS')
        require(set(x['role_snapshot'])<=set(c['roles']),'unknown role')
        assets={a['asset_id']:a['revision'] for a in c['assets']}; require(x['asset_id']=='UNKNOWN' or x['asset_id'] in assets,'unknown asset'); require(x['asset_revision']==assets.get(x['asset_id'],0),'STALE_ASSET')
        sources={s['version_id']:s for s in c['sources']}
        for e in x['confirmed_observations']:
            r=e['source_ref']; s=sources.get(r['version_id']); require(s and s['document_id']==r['document_id'] and r['section'] in s['sections'],'unresolved evidence source'); require(stamp(e['observed_at'])<=stamp(e['recorded_at'])<=now,'future evidence')
        roles=set(x['role_snapshot']); scope=x['context']['scope']; rows=x['confirmed_observations']
        issue='ESCALATE'; procedure=None; check=None; guards=[]; refs=[]; candidates=[]; reasons=['NO_AUTHORIZED_PROCEDURE']; expiry=now+timedelta(minutes=5)
        # No references from unapproved, expired or unauthorized documents in the output.
        eligible=[p for p in c['procedures'] if p['status']=='PUBLISHED' and stamp(p['valid_from'])<=now and (p['valid_to'] is None or now<stamp(p['valid_to'])) and x['asset_id'] in p['asset_ids'] and scope in p['allowed_scope'] and roles.intersection(p['allowed_roles'])]
        # Degraded modes only provide documentation, never permission to apply normal-mode procedures.
        if x['context']['mode']!='NORMAL':
            reasons=['MODE_NOT_AUTHORIZED']; eligible=[]
        if len(eligible)>1:
            reasons=['PROCEDURE_CONFLICT']; issue='BLOCKED'
        elif len(eligible)==1:
            p=eligible[0]; ref=p['source_ref']; candidates=[ref]; refs=[ref]
            if p['valid_to']: expiry=min(expiry,stamp(p['valid_to']))
            predicates=[(q,truth(rows,q['code'])) for q in p['predicates']]
            failures=[(q,t) for q,t in predicates if t[0]!=q['required_truth']]
            states=[t[0] for q,t in failures]; pre='CONFLICT' if 'CONFLICT' in states else 'FALSE' if any(s!='UNKNOWN' for s in states) else 'UNKNOWN' if states else 'TRUE'
            reasons=['PRECONDITIONS_'+pre]
            evidence=sorted({e for q,t in predicates for e in t[1]})
            for n,state,reason,ids in [(1,'TRUE','PUBLISHED_INTEGRITY',[]),(2,'TRUE','SCOPE_MATCH',[]),(3,'TRUE','ROLE_MATCH',[]),(4,pre,'PREDICATES_'+pre,evidence),(5,'CONFLICT' if pre=='CONFLICT' else 'TRUE','CONFLICT' if pre=='CONFLICT' else 'NO_CONFLICT',evidence),(6,'TRUE','FRESH_SNAPSHOT',[])]:
                guards.append({'guard_id':f'G0{n}','truth_state':state,'reason_code':reason,'evidence_ids':ids,'source_ref':ref,'evaluated_at':at})
            if pre=='TRUE': issue='APPLICABLE'; procedure=p['version_id']; reasons=['ALL_GUARDS_TRUE']
            elif pre=='UNKNOWN':
                unknown={q['code'] for q,t in failures}; admissible=[]
                for ch in c['checks']:
                    useful=unknown.intersection(ch['expected_observation_codes'])
                    if ch['procedure_version_id']==p['version_id'] and ch['check_id'] in p['check_ids'] and ch['check_id'] not in completed and roles.intersection(ch['allowed_roles']) and scope in ch['allowed_scope'] and useful and set(ch['order_constraints'])<=set(completed) and all(truth(rows,q['code'])[0]==q['required_truth'] for q in ch['required_predicates']):
                        admissible.append((-len(useful),ch['effort_rank'],ch['check_id'],ch))
                if admissible:
                    ch=min(admissible,key=lambda v:v[:3])[3]; check=ch['check_id']; issue='NEED_EVIDENCE'; refs.append(ch['source_ref']); reasons=['AUTHORIZED_CHECK']
                else: reasons=['NO_AUTHORIZED_CHECK']
            else: issue='BLOCKED'
        d={k:x[k] for k in ('incident_id','revision','corpus_version','policy_version','entitlement_revision','asset_revision')}
        d.update(issue=issue,applicable_procedure_version=procedure,candidate_refs=candidates,guard_results=guards,next_check_id=check,reason_codes=reasons,source_refs=refs,evaluated_at=at,input_digest=canonical_digest(x),valid_until=expiry.isoformat())
        d['decision_id']='D-'+canonical_digest([d,self.digest,list(completed)])
        return validate('Decision',d)

class ControlledIncident(Incident):
    """G2 command boundary; only trusted Actor adapter in process. Not yet transactional."""
    def __init__(self,registry,engine,*args):
        require(canonical_digest(registry._data)==engine.digest,'registry/engine mismatch')
        super().__init__(registry,*args); self.engine=engine; self._issued={}
    def _completed(self,s):
        return tuple(e['payload']['check_id'] for e in s['events'] if e['event_type']=='CHECK_CONFIRMED' and e['payload']['context_ref']==s['context']['context_ref'])
    def _input(self,actor):
        # Same snapshot contract in protected states, without changing domain state.
        self._registry.actor(actor,True); s=self._state
        return validate('DiagnosticInput',{'incident_id':s['incident_id'],'revision':s['revision'],'corpus_version':self._registry.corpus_version,'policy_version':self._registry.policy_version,'entitlement_revision':actor.entitlement_revision,'asset_revision':s['asset_revision'],'asset_id':s['asset_id'],'confirmed_observations':deepcopy(self._active()),'context':deepcopy(s['context']),'actor_id':actor.actor_id,'role_snapshot':list(actor.roles)})
    def evaluate(self,actor,at):
        self._qualifying(self._state); require(stamp(at)>=stamp(self._state['events'][-1]['at']),'nonmonotonic evaluation time')
        d=self.engine.evaluate(self._input(actor),at,self._completed(self._state)); self._issued[d['decision_id']]=deepcopy(d); return deepcopy(d)
    def _authorized(self,expected,actor,at,decision_id,issue):
        s=self._start(expected,actor,at,True); self._qualifying(s); d=self._issued.get(decision_id)
        require(d is not None and d['issue']==issue,'UNKNOWN_OR_WRONG_DECISION'); require(stamp(d['evaluated_at'])<=stamp(at)<stamp(d['valid_until']),'STALE_DECISION_TIME')
        x=self._input(actor); require(canonical_digest(x)==d['input_digest'],'STALE_DECISION')
        fresh=self.engine.evaluate(x,at,self._completed(s)); require((fresh['issue'],fresh['next_check_id'],fresh['applicable_procedure_version'])==(d['issue'],d['next_check_id'],d['applicable_procedure_version']),'STALE_DECISION'); return s,d
    def confirm_check(self,expected,actor,at,decision_id,code,value,evidence_id,event_id):
        s,d=self._authorized(expected,actor,at,decision_id,'NEED_EVIDENCE'); ch=next(c for c in self.engine.corpus['checks'] if c['check_id']==d['next_check_id']); require(code in ch['expected_observation_codes'] and (value is None or type(value) is bool),'invalid check observation')
        self._record_evidence(s,actor,at,evidence_id,event_id,code,value,ch['source_ref'],d['decision_id'],ch['check_id'],'CONFIRMED')
        self._record(s,'CHECK_CONFIRMED',actor,at,{'check_id':ch['check_id'],'context_ref':s['context']['context_ref'],'decision':d,'evidence':s['evidence'][-1],'confirmation':s['confirmations'][-1],'provenance':s['provenance'][evidence_id]})
    def _record_evidence(self,s,actor,at,eid,ev,code,value,ref,decision_id,check_id,kind):
        require(not any(e['evidence_id']==eid for e in s['evidence']) and not any(e['event_id']==ev for e in s['confirmations']),'duplicate evidence or confirmation')
        e={'evidence_id':eid,'assertion_type':kind,'code':code,'value':value,'unit':None,'source_ref':deepcopy(ref),'observed_at':at,'recorded_at':at,'status':'ACTIVE','supersedes_id':None,'context_ref':s['context']['context_ref'],'actor_id':actor.actor_id}
        v={'event_id':ev,'incident_id':s['incident_id'],'expected_revision':s['revision'],'decision_id':decision_id,'check_id':check_id,'evidence_id':eid,'observation_code':code,'value':value,'source':deepcopy(ref),'actor_id':actor.actor_id,'entitlement_revision':actor.entitlement_revision,'confirmed_at':at,'status':'CONFIRMED','reason':'Human documentary confirmation (synthetic)'}
        validate('Evidence',e); validate('ConfirmationEvent',v); s['evidence'].append(e); s['confirmations'].append(v); s['provenance'][eid]={'source_sha256':self._registry.source(ref),'parent_id':None,'model_ref':None,'report_digest':canonical_digest(s['report'])}
    def accept(self,expected,actor,at,decision_id):
        s,d=self._authorized(expected,actor,at,decision_id,'APPLICABLE'); s['state']=State.PROCEDURE_APPLICABLE.value; s['guidance']={'decision':d,'context_ref':s['context']['context_ref'],'actor':actor.actor_id,'roles':list(actor.roles),'entitlement_revision':actor.entitlement_revision,'steps':[]}; self._record(s,'PROCEDURE_ACCEPTED',actor,at,deepcopy(s['guidance']))
    def _guide(self,expected,actor,at,state):
        s=self._start(expected,actor,at,True); require(s['state']==state,'invalid guided state'); g=s['guidance']; d=g['decision']; require(stamp(at)<stamp(d['valid_until']) and actor.actor_id==g['actor'] and list(actor.roles)==g['roles'] and actor.entitlement_revision==g['entitlement_revision'] and s['context']['context_ref']==g['context_ref'],'STALE_GUIDANCE')
        fresh=self.engine.evaluate(self._input(actor),at,self._completed(s)); require(fresh['issue']=='APPLICABLE' and fresh['applicable_procedure_version']==d['applicable_procedure_version'],'STALE_GUIDANCE'); return s,d
    def begin_guidance(self,expected,actor,at):
        s,d=self._guide(expected,actor,at,State.PROCEDURE_APPLICABLE.value); s['state']=State.IN_PROGRESS.value; self._record(s,'GUIDANCE_STARTED',actor,at,{'decision_id':d['decision_id']})
    def confirm_step(self,expected,actor,at,step_id):
        s,d=self._guide(expected,actor,at,State.IN_PROGRESS.value); require(d['applicable_procedure_version']=='DEMO-P01-v2' and step_id=='DEMO-STEP-01' and not s['guidance']['steps'],'unknown, unordered or repeated step'); ref={'document_id':'DEMO-P01','version_id':'DEMO-P01-v2','section':'S3'}; self._registry.source(ref); s['guidance']['steps'].append(step_id); self._record(s,'STEP_CONFIRMED',actor,at,{'step_id':step_id,'source_ref':ref,'decision_id':d['decision_id']})
    def request_verification(self,expected,actor,at):
        s,d=self._guide(expected,actor,at,State.IN_PROGRESS.value); require(d['applicable_procedure_version']!='DEMO-P01-v2' or s['guidance']['steps']==['DEMO-STEP-01'],'required step not confirmed'); s['state']=State.PENDING_VERIFICATION.value; self._record(s,'VERIFICATION_REQUESTED',actor,at,{'decision_id':d['decision_id']})
    def _criteria(self,d):
        p=next(p for p in self.engine.corpus['procedures'] if p['version_id']==d['applicable_procedure_version']); return next(c for c in self.engine.corpus['outcome_criteria'] if c['criteria_id']==p['outcome_criteria_id'])
    def confirm_outcome(self,expected,actor,at,code,value,evidence_id,event_id):
        s,d=self._guide(expected,actor,at,State.PENDING_VERIFICATION.value); c=self._criteria(d); require(code in c['required_codes'] and type(value) is bool,'invalid outcome criterion'); self._record_evidence(s,actor,at,evidence_id,event_id,code,value,c['source_ref'],d['decision_id'],None,'OUTCOME_EVIDENCE'); self._record(s,'OUTCOME_EVIDENCE_CONFIRMED',actor,at,{'evidence':s['evidence'][-1],'confirmation':s['confirmations'][-1],'provenance':s['provenance'][evidence_id]})
    def verify_outcome(self,expected,actor,at):
        s,d=self._guide(expected,actor,at,State.PENDING_VERIFICATION.value); c=self._criteria(d); ids=[]
        for code in c['required_codes']:
            rows=[e for e in s['evidence'] if e['assertion_type']=='OUTCOME_EVIDENCE' and e['status']=='ACTIVE' and e['context_ref']==s['context']['context_ref'] and e['code']==code and any(v['evidence_id']==e['evidence_id'] and v['decision_id']==d['decision_id'] for v in s['confirmations'])]
            require(rows and all(e['value'] is True for e in rows),'OUTCOME_NOT_VERIFIED'); ids.extend(e['evidence_id'] for e in rows)
        s['state']=State.RESOLVED_VERIFIED.value; self._record(s,'OUTCOME_VERIFIED',actor,at,{'decision_id':d['decision_id'],'criteria_id':c['criteria_id'],'evidence_ids':ids,'source_ref':c['source_ref']})
    def close_unverified(self,expected,actor,at,reason):
        s=self._start(expected,actor,at,True); require(s['state']==State.PENDING_VERIFICATION.value,'invalid close state'); s['state']=State.CLOSED_UNVERIFIED.value; self._record(s,'CLOSED_UNVERIFIED',actor,at,{'reason':text(reason)})
    def reset_guidance(self,expected,actor,at,reason):
        s=self._start(expected,actor,at,True); require(s['state'] in ('PROCEDURE_APPLICABLE','IN_PROGRESS','PENDING_VERIFICATION'),'no guidance to reset'); s['state']='QUALIFYING'; s.pop('guidance',None); s['context']['context_ref']=f"{s['incident_id']}:CTX:{expected+1}"; self._record(s,'GUIDANCE_INVALIDATED',actor,at,{'reason':text(reason),'context_ref':s['context']['context_ref']})
    def prepare_escalation(self,expected,actor,at,decision_id):
        d=self._issued.get(decision_id); require(d and d['issue'] in ('BLOCKED','ESCALATE'),'no escalation decision'); s,d=self._authorized(expected,actor,at,decision_id,d['issue']); self._record(s,'ESCALATION_PREPARED',actor,at,{'decision':d,'transmitted':False}); return {'status':'PREPARED','transmitted':False,'reason_codes':d['reason_codes']}
    def degraded_document(self,actor,mode_id):
        self._registry.actor(actor); self.engine.current(); matches=[m for m in self.engine.corpus['degraded_modes'] if m['mode_id']==mode_id and set(actor.roles).intersection(m['allowed_roles'])]; require(len(matches)==1,'mode document not authorized'); return deepcopy(matches[0])
