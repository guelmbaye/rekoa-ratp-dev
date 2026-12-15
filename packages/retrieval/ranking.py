"""Section-preserving reference ranker. Synthetic small-corpus baseline, not pgvector.
Vector fusion is separately testable; no model is bundled or silently simulated.
"""
from collections import Counter
from hashlib import sha256
from math import log, sqrt, isfinite
import re, unicodedata

MARKER = re.compile(r'^\[([A-Za-z0-9_-]+)\][ \t]*\r?$', re.M)
CODE = re.compile(r'\b(?:chk-\d+|demo-[a-z0-9-]+|c[123]|v1|m[12])\b')

def tokens(text):
    plain=''.join(x for x in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(x))
    return re.findall(r'[a-z0-9]+(?:-[a-z0-9]+)*',plain)

def segment(doc):
    raw=doc['text']; digest=sha256(raw.encode('utf-8')).hexdigest()
    if digest!=doc['sha256']: raise ValueError('SOURCE_HASH_MISMATCH')
    matches=list(MARKER.finditer(raw))
    if [m.group(1) for m in matches]!=doc['sections'] or len(set(doc['sections']))!=len(matches): raise ValueError('SECTION_MANIFEST_MISMATCH')
    blocks=[]
    for j,m in enumerate(matches):
        start=m.start(); end=matches[j+1].start() if j+1<len(matches) else len(raw); excerpt=raw[start:end]
        if not raw[m.end():end].strip() or len(excerpt)>12000: raise ValueError('INVALID_SECTION')
        blocks.append({'source_ref':{'document_id':doc['document_id'],'version_id':doc['version_id'],'section':m.group(1)},'source_sha256':digest,'start_char':start,'end_char':end,'exact_excerpt':excerpt,'excerpt_sha256':sha256(excerpt.encode('utf-8')).hexdigest()})
    return blocks

def block_key(b):
    r=b['source_ref']; return (r['version_id'],r['section'])

def lexical_rank(query, blocks):
    q=set(tokens(query)); docs=[Counter(tokens(b['exact_excerpt']+' '+b['source_ref']['document_id']+' '+b['source_ref']['version_id'])) for b in blocks]; n=len(docs)
    if not n or not q: return []
    exact={x for x in q if CODE.fullmatch(x)}; avg=sum(sum(d.values()) for d in docs)/n or 1
    df=Counter(w for d in docs for w in d); out=[]
    for b,d in zip(blocks,docs):
        if exact and not exact.issubset(d): continue
        matched=q & d.keys(); score=sum(log(1+(n-df[w]+.5)/(df[w]+.5))*d[w]*2.2/(d[w]+1.2*(.25+.75*sum(d.values())/avg)) for w in matched)
        if score>0: out.append((block_key(b),score,sorted(matched)))
    return sorted(out,key=lambda x:(-x[1],x[0]))[:20]

def cosine_rank(query_vector, block_vectors, *, threshold=.35):
    def vector(v):
        if not isinstance(v,(list,tuple)) or not v or len(v)>4096 or any(type(x) not in (int,float) or not isfinite(x) for x in v): raise ValueError('INVALID_VECTOR')
        norm=sqrt(sum(x*x for x in v))
        if not isfinite(norm) or norm==0: raise ValueError('INVALID_VECTOR')
        return [x/norm for x in v]
    q=vector(query_vector); result=[]
    for key,v in block_vectors.items():
        v=vector(v)
        if len(v)!=len(q): raise ValueError('VECTOR_DIMENSION_MISMATCH')
        score=sum(x*y for x,y in zip(q,v))
        if score>=threshold: result.append((key,score,[]))
    return sorted(result,key=lambda x:(-x[1],x[0]))[:20]

def fuse(blocks, lexical, semantic=(), *, limit=8):
    by_key={block_key(b):b for b in blocks}; scores={}; channels={}; matches={}
    for name,ranking in [('LEXICAL',lexical),('SEMANTIC',semantic)]:
        seen=set()
        for pos,(key,score,words) in enumerate(ranking[:20],1):
            if key not in by_key or key in seen: raise ValueError('INVALID_RANK_REFERENCE')
            seen.add(key); scores[key]=scores.get(key,0)+1/(60+pos); channels.setdefault(key,[]).append(name); matches.setdefault(key,set()).update(words)
    keys=sorted(scores,key=lambda k:(-scores[k],k))[:limit]
    return [{**by_key[k],'rank':j,'retrieval_channels':channels[k],'match_reasons':sorted(matches[k]),'rrf_score':scores[k],'read_scope':'AUTHORIZED_DOCUMENT_READ','not_authorization':True} for j,k in enumerate(keys,1)]
