"""G5a read-only retrieval. Reauthorize before returning; never dispatch commands."""
from hashlib import sha256
from time import perf_counter
from packages.application.service import reject
from packages.contracts.validation import canonical_digest, ContractError
from packages.domain.incident import stamp
from packages.retrieval.ranking import segment, lexical_rank, fuse, tokens


def snapshot(service, token, iid=None, revision=None):
    with service.db.transaction() as c:
        b=service.bound(c); actor,grants=b.actor(c,token,'READ'); corpus=b.engine.corpus
        context=None
        if iid is not None:
            i=b.load(c,iid,actor); s=i.snapshot()
            if s['revision']!=revision: reject(409,'STALE_REVISION')
            context={'incident_id':iid,'revision':revision,'asset_id':s['asset_id'],'context':s['context']}
        at=stamp(service.clock()); roles=set(actor.roles)
        visible=set()
        for p in corpus['procedures']:
            if p['status']!='PUBLISHED' or not roles.intersection(p['allowed_roles']) or stamp(p['valid_from'])>at or (p['valid_to'] and at>=stamp(p['valid_to'])): continue
            if context and ((context['asset_id']!='UNKNOWN' and context['asset_id'] not in p['asset_ids']) or (context['context']['scope']!='UNKNOWN' and context['context']['scope'] not in p['allowed_scope'])): continue
            visible.add(p['version_id'])
        visible.update(m['source_ref']['version_id'] for m in corpus['degraded_modes'] if roles.intersection(m['allowed_roles']))
        blocks=[]
        try:
            for src in corpus['sources']:
                if src['version_id'] not in visible: continue
                raw=(service.root/src['path']).read_bytes()
                if sha256(raw).hexdigest()!=src['sha256']: raise ValueError('SOURCE_HASH_MISMATCH')
                blocks.extend(segment({**src,'text':raw.decode('utf-8')}))
        except (OSError,UnicodeError,ValueError,ContractError): reject(503,'KNOWLEDGE_INTEGRITY')
        meta={'corpus_version':corpus['corpus_version'],'corpus_digest':canonical_digest(corpus),'entitlement_revision':actor.entitlement_revision,'context':context}
        digest=canonical_digest([meta,actor.actor_id,sorted(actor.roles),sorted(grants),blocks]); return meta,blocks,digest

def retrieve(service,token,query,iid=None,revision=None):
    if type(query) is not str or not 0<len(query.strip())<=200 or not tokens(query): reject(422,'INVALID_QUERY')
    if (iid is None)!=(revision is None) or (iid is not None and (type(revision) is not int or revision<0 or not iid or len(iid)>128)): reject(422,'INVALID_CONTEXT')
    start=perf_counter(); meta,blocks,binding=snapshot(service,token,iid,revision)
    hits=fuse(blocks,lexical_rank(query,blocks))
    # Do not return a stale read after publication, entitlement changes or context mutation.
    _,_,current=snapshot(service,token,iid,revision)
    if current!=binding: reject(409,'STALE_RETRIEVAL')
    return {**meta,'status':'RESULTS' if hits else 'ABSTAIN','abstention_reason':None if hits else 'NO_MATCH_IN_AUTHORIZED_CORPUS','retrieval_mode':'LEXICAL_ONLY','semantic_status':'NOT_CONFIGURED','ranker':'BM25_RRF_REFERENCE_V1','hits':hits,'latency_ms':round((perf_counter()-start)*1000,2),'exploratory_only':True,'not_authorization':True,'synthetic_only':True}
