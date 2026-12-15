"""Only explicitly named synthetic predicate codes; exact full-clause provenance."""
import json,re
from hashlib import sha256
from packages.extraction.demo_lexicon import identify
LABELS=('TRUE','FALSE','UNKNOWN','ABSTAIN')
CODES=re.compile(r'\b(?:C\d+|V\d+)\b',re.I)

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('DUPLICATE_KEY')
        d[k]=v
    return d

def parse_label(raw):
    if type(raw) is not str or len(raw)>128:raise ValueError('INVALID_MODEL_OUTPUT')
    d=json.loads(raw,object_pairs_hook=unique)
    if type(d) is not dict or set(d)!= {'value'} or type(d['value']) is not str or d['value'] not in LABELS:raise ValueError('INVALID_MODEL_OUTPUT')
    return d['value']

def candidates(text,allowed):
    if type(text) is not str or not 0<len(text)<=4000:raise ValueError('INVALID_REPORT')
    out=[]
    for m in re.finditer(r'[^\n\r;.!?]+[.!?]?',text):
        q=m.group().strip(); codes={x.upper() for x in CODES.findall(q)}
        if not q or len(q)>350 or q.endswith('?'):continue
        if codes:
            if len(codes)!=1 or not codes<=set(allowed):continue
            code=next(iter(codes))
        else:
            code=identify(q,set(allowed))
            if not code:continue
        start=m.start()+len(m.group())-len(m.group().lstrip());out.append({'code':code,'quote':q,'start':start,'end':start+len(q)})
    if len(out)>8:raise ValueError('TOO_MANY_CANDIDATES')
    return out

def proposals(text,clauses,raw):
    if type(raw) is not list or len(raw)!=len(clauses):raise ValueError('INVALID_MODEL_BATCH')
    result=[]
    for c,r in zip(clauses,raw):
        v=parse_label(r)
        if text[c['start']:c['end']]!=c['quote']:raise ValueError('INVALID_SPAN')
        if v=='ABSTAIN':continue
        # A narrow explicit-literal check detects obvious polarity reversals; not semantic proof.
        literal=re.fullmatch(r'\s*'+re.escape(c['code'])+r'\s*(?:est|is|=|:)\s*(vrai|true|faux|false|inconnu|unknown)\s*[.!]?\s*',c['quote'],re.I)
        if literal and {'vrai':'TRUE','true':'TRUE','faux':'FALSE','false':'FALSE','inconnu':'UNKNOWN','unknown':'UNKNOWN'}[literal[1].lower()]!=v:raise ValueError('EXPLICIT_POLARITY_MISMATCH')
        result.append({**c,'value':{'TRUE':True,'FALSE':False,'UNKNOWN':None}[v],'assertion_type':'EXTRACTED_CANDIDATE','requires_human_confirmation':True,'quote_sha256':sha256(c['quote'].encode()).hexdigest()})
    for p in result:
        vals={x['value'] for x in result if x['code']==p['code']}
        p['divergent_candidates']=len(vals)>1
        p['contradictory_candidates']=True in vals and False in vals
    return result
