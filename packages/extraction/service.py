"""Read-only endpoint; owner CHECK, current incident/corpus/session before and after."""
from packages.application.service import reject,identifier
from packages.contracts.validation import canonical_digest
from packages.domain.incident import stamp
from packages.extraction.contract import candidates,proposals
from packages.extraction.local_llm import LocalLLM

def snapshot(service,token,iid,revision):
    identifier(iid)
    if type(revision) is not int or revision<0:reject(422,'INVALID_REVISION')
    with service.db.transaction() as c:
        b=service.bound(c);a,g=b.actor(c,token,'CHECK');s=b.load(c,iid,a).snapshot();corpus=b.engine.corpus
        if s['revision']!=revision:reject(409,'STALE_REVISION')
        if s['state']!='QUALIFYING' or s['asset_id']=='UNKNOWN' or s['context']['scope']=='UNKNOWN':reject(409,'QUALIFICATION_CONTEXT_REQUIRED')
        at=stamp(service.clock());allowed=set()
        for p in corpus['procedures']:
            if p['status']=='PUBLISHED' and s['asset_id'] in p['asset_ids'] and s['context']['scope'] in p['allowed_scope'] and set(a.roles).intersection(p['allowed_roles']) and stamp(p['valid_from'])<=at and (not p['valid_to'] or at<stamp(p['valid_to'])):
                allowed.update(x['code'] for x in p['predicates'])
        allowed&={'C1','C2','C3'}
        meta={'incident_id':iid,'revision':revision,'context_ref':s['context']['context_ref'],'asset_id':s['asset_id'],'corpus_version':corpus['corpus_version'],'corpus_digest':canonical_digest(corpus),'entitlement_revision':a.entitlement_revision,'report_digest':canonical_digest(s['report'])}
        return meta,s['report']['text'],sorted(allowed),canonical_digest([meta,a.actor_id,sorted(a.roles),sorted(g),sorted(allowed)])

def extract(service,token,iid,revision,llm=None):
    meta,text,allowed,binding=snapshot(service,token,iid,revision);items=[];metrics=None;model=None;status='ABSTAIN';reason='NO_EXPLICIT_CANDIDATES';kind='NOT_RUN'
    try:clauses=candidates(text,allowed)
    except ValueError:clauses=[];reason='REPORT_OUTSIDE_EXTRACTION_SCOPE'
    if clauses:
        if llm is None:reason='MODEL_NOT_CONFIGURED'
        else:
            try:
                r=llm.infer(clauses);items=proposals(text,clauses,r['outputs']);model=r['identity'];metrics={k:r[k] for k in ('load_ms','inference_ms','device')}
                kind='REAL_LOCAL_LLM' if type(llm) is LocalLLM else 'FIXTURE_ONLY';model=model if kind=='REAL_LOCAL_LLM' else None;status='PROPOSALS' if items else 'ABSTAIN';reason=None if items else 'MODEL_ABSTAINED'
            except Exception:items=[];model=None;metrics=None;kind='FAILED';reason='MODEL_OR_OUTPUT_UNAVAILABLE'
    _,_,_,current=snapshot(service,token,iid,revision)
    if current!=binding:reject(409,'STALE_EXTRACTION')
    return {**meta,'status':status,'reason':reason,'model_status':kind,'model':model,'metrics':metrics,'proposals':items,'manual_fallback':True,'not_authorization':True,'requires_human_confirmation':True,'persisted':False,'synthetic_only':True}
