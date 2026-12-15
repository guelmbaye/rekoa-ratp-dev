"""G5b2: PostgreSQL FTS/pgvector, exact references and SQLite reference unchanged."""
from time import perf_counter
from packages.application.service import reject
from packages.retrieval.service import snapshot
from packages.retrieval.ranking import CODE,tokens,lexical_rank,fuse
from packages.retrieval.hybrid import retrieve_hybrid,THRESHOLD
from packages.retrieval.postgres_rank import postgres_rank,vector_literal


def retrieve_pg(service,token,query,iid=None,revision=None,*,embedder=None):
    if not service.db.postgres:
        return {**retrieve_hybrid(service,token,query,iid,revision,embedder=embedder),'ranking_backend':'PYTHON_REFERENCE'}
    if type(query) is not str or not 0<len(query.strip())<=200 or not any(c.isalnum() for c in query):reject(422,'INVALID_QUERY')
    if (iid is None)!=(revision is None) or (iid is not None and (type(revision) is not int or revision<0 or not iid or len(iid)>128)):reject(422,'INVALID_CONTEXT')
    if any(CODE.fullmatch(t) for t in tokens(query)):
        return {**retrieve_hybrid(service,token,query,iid,revision,embedder=embedder),'ranking_backend':'EXACT_REFERENCE_PYTHON'}
    start=perf_counter();meta,blocks,binding=snapshot(service,token,iid,revision)
    status='NOT_CONFIGURED';model=None;mode='LEXICAL_ONLY';backend='NO_AUTHORIZED_PASSAGES';sem=[];lex=[];vectors=None
    if embedder is not None and blocks:
        try:
            vectors=embedder.encode([query]+[b['exact_excerpt'] for b in blocks])
            if len(vectors)!=len(blocks)+1:raise ValueError('VECTOR_COUNT_MISMATCH')
            for v in vectors:vector_literal(v)
            if embedder.kind=='REAL_LOCAL_MODEL':status='REAL_LOCAL_INFERENCE';model=embedder.identity['model_id']+'@'+embedder.identity['revision']
            elif embedder.kind=='FIXTURE_ONLY':status='FIXTURE_ONLY'
            else:raise ValueError('UNKNOWN_MODEL_KIND')
        except Exception:
            vectors=None;model=None;status='UNAVAILABLE_LEXICAL_FALLBACK'
    elif embedder is not None:status='NO_AUTHORIZED_PASSAGES'
    if blocks and (tokens(query) or vectors is not None):
        try:
            lex,sem=postgres_rank(service.db,query,blocks,vectors,THRESHOLD)
            backend='POSTGRES_FTS_PGVECTOR' if vectors is not None else 'POSTGRES_FTS'
            mode='HYBRID_RRF' if sem else 'LEXICAL_ONLY'
        except Exception:
            # Honest fallback; cannot report pgvector if the SQL failed. No vector hits from failed rank.
            lex=lexical_rank(query,blocks);sem=[];backend='PYTHON_FALLBACK';mode='LEXICAL_ONLY';model=None;status='UNAVAILABLE_LEXICAL_FALLBACK'
    hits=fuse(blocks,lex,sem)
    _,_,current=snapshot(service,token,iid,revision)
    if current!=binding:reject(409,'STALE_RETRIEVAL')
    return {**meta,'status':'RESULTS' if hits else 'ABSTAIN','abstention_reason':None if hits else 'NO_MATCH_IN_AUTHORIZED_CORPUS','retrieval_mode':mode,'semantic_status':status,'model':model,'semantic_threshold':THRESHOLD,'ranker':'FTS_COSINE_RRF_G5B2','ranking_backend':backend,'hits':hits,'latency_ms':round((perf_counter()-start)*1000,2),'exploratory_only':True,'not_authorization':True,'synthetic_only':True}
