"""G5b1: exact references remain lexical; natural-language queries may use local vectors.
No corpus mutation. Snapshot is checked again even after inference errors.
"""
from time import perf_counter
from packages.application.service import reject
from packages.retrieval.service import snapshot
from packages.retrieval.ranking import CODE, tokens, lexical_rank, cosine_rank, fuse, block_key

THRESHOLD=.35  # exploratory, not a probability or safety threshold

def retrieve_hybrid(service,token,query,iid=None,revision=None,*,embedder=None):
    if type(query) is not str or not 0<len(query.strip())<=200 or not any(c.isalnum() for c in query): reject(422,'INVALID_QUERY')
    if (iid is None)!=(revision is None) or (iid is not None and (type(revision) is not int or revision<0 or not iid or len(iid)>128)): reject(422,'INVALID_CONTEXT')
    start=perf_counter(); meta,blocks,binding=snapshot(service,token,iid,revision)
    lex=lexical_rank(query,blocks); sem=[]; status='NOT_CONFIGURED'; mode='LEXICAL_ONLY'; model=None
    if any(CODE.fullmatch(t) for t in tokens(query)):
        status='EXACT_REFERENCE_LEXICAL'
    elif embedder is not None and blocks:
        # Model is server-configured, not supplied by callers. Only approved blocks enter it.
        try:
            vectors=embedder.encode([query]+[b['exact_excerpt'] for b in blocks])
            if len(vectors)!=len(blocks)+1: raise ValueError('EMBEDDING_COUNT_MISMATCH')
            sem=cosine_rank(vectors[0],dict(zip(map(block_key,blocks),vectors[1:])),threshold=THRESHOLD)
            if embedder.kind=='REAL_LOCAL_MODEL':
                status='REAL_LOCAL_INFERENCE'; model=embedder.identity['model_id']+'@'+embedder.identity['revision']
            elif embedder.kind=='FIXTURE_ONLY': status='FIXTURE_ONLY'
            else: raise ValueError('UNKNOWN_MODEL_KIND')
            mode='HYBRID_RRF' if sem else 'LEXICAL_ONLY'
        except Exception:
            # No raw error, token, query or source data exposed; no simulated semantic hit.
            sem=[]; status='UNAVAILABLE_LEXICAL_FALLBACK'; model=None
    elif embedder is not None: status='NO_AUTHORIZED_PASSAGES'
    hits=fuse(blocks,lex,sem)
    _,_,current=snapshot(service,token,iid,revision)
    if current!=binding: reject(409,'STALE_RETRIEVAL')
    return {**meta,'status':'RESULTS' if hits else 'ABSTAIN','abstention_reason':None if hits else 'NO_MATCH_IN_AUTHORIZED_CORPUS','retrieval_mode':mode,'semantic_status':status,'model':model,'semantic_threshold':THRESHOLD,'ranker':'BM25_COSINE_RRF_G5B1','hits':hits,'latency_ms':round((perf_counter()-start)*1000,2),'exploratory_only':True,'not_authorization':True,'synthetic_only':True}
