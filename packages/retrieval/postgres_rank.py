"""Exact request-scoped PostgreSQL FTS + pgvector ranking (no durable index).
Only authorized snapshot passages supplied by the application are inserted. No
DDL against business tables and no model inference within the DB transaction.
"""
import json, math
from packages.retrieval.ranking import block_key, tokens
from packages.retrieval.local_embedding import DIMENSION


def vector_literal(v):
    if not isinstance(v,(list,tuple)) or len(v)!=DIMENSION or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
        raise ValueError('INVALID_VECTOR')
    norm=math.sqrt(sum(x*x for x in v))
    if not math.isfinite(norm) or norm==0: raise ValueError('INVALID_VECTOR')
    return json.dumps([x/norm for x in v],separators=(',',':'),allow_nan=False)


def postgres_rank(db,query,blocks,vectors=None,threshold=.35):
    if not db.postgres: raise ValueError('POSTGRES_REQUIRED')
    if len(blocks)>64 or len({block_key(b) for b in blocks})!=len(blocks): raise ValueError('INVALID_PASSAGE_SET')
    q=sorted(set(tokens(query))); terms=sorted(set(w for t in q for w in t.split('-') if w))
    if not blocks or (not terms and vectors is None): return [],[]
    vv=None if vectors is None else [vector_literal(v) for v in vectors]
    if vv is not None and len(vv)!=len(blocks)+1: raise ValueError('VECTOR_COUNT_MISMATCH')
    c=db.connect()
    try:
        # Dedicated connection, not the business transaction mutex. Extension is provisioned by admin.
        if vv is not None:
            c.execute('CREATE TEMP TABLE rekoa_rank (idx integer PRIMARY KEY, doc tsvector NOT NULL, embedding public.vector(384) NOT NULL) ON COMMIT DROP')
        else:
            c.execute('CREATE TEMP TABLE rekoa_rank (idx integer PRIMARY KEY, doc tsvector NOT NULL) ON COMMIT DROP')
        for i,b in enumerate(blocks):
            ref=b['source_ref']; text=' '.join(tokens(b['exact_excerpt']+' '+ref['document_id']+' '+ref['version_id']))
            if vv is not None: c.execute("INSERT INTO pg_temp.rekoa_rank VALUES (%s,to_tsvector('simple',%s),%s::public.vector)",(i,text,vv[i+1]))
            else: c.execute("INSERT INTO pg_temp.rekoa_rank VALUES (%s,to_tsvector('simple',%s))",(i,text))
        # Query terms come from normalized alphanumeric tokens, never raw SQL.
        query_expr=' | '.join(terms)
        rows=c.execute("WITH q AS (SELECT to_tsquery('simple',%s) AS t) SELECT idx,ts_rank_cd(doc,q.t) AS score FROM pg_temp.rekoa_rank CROSS JOIN q WHERE doc @@ q.t ORDER BY score DESC,idx LIMIT 20",(query_expr,)).fetchall() if terms else []
        def lexical(row):
            i,score=row; b=blocks[i]; ref=b['source_ref']; return block_key(b),float(score),sorted(set(q)&set(tokens(b['exact_excerpt']+' '+ref['document_id']+' '+ref['version_id'])))
        lex=[lexical(row) for row in rows]; sem=[]
        if vv is not None:
            rows=c.execute('WITH ranked AS (SELECT idx,1-(embedding OPERATOR(public.<=>) %s::public.vector) AS score FROM pg_temp.rekoa_rank) SELECT idx,score FROM ranked WHERE score >= %s ORDER BY score DESC,idx LIMIT 20',(vv[0],threshold)).fetchall()
            sem=[(block_key(blocks[i]),float(score),[]) for i,score in rows]
        c.commit();return lex,sem
    except BaseException:
        c.rollback();raise
    finally:c.close()


def extension_info(db):
    c=db.connect()
    try:
        row=c.execute("SELECT current_setting('server_version_num'),e.extversion,n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='vector'").fetchone()
        if not row or int(row[0])//10000!=16 or row[2]!='public': raise ValueError('POSTGRES16_VECTOR_PUBLIC_REQUIRED')
        return {'postgres_version_num':int(row[0]),'pgvector_version':row[1],'extension_schema':row[2]}
    finally:c.close()
