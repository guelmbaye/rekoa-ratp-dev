"""Evaluate the whole candidate pipeline, including missed subjects, not merely the classifier."""
import json,re,time
from collections import Counter
from pathlib import Path
from packages.extraction.contract import candidates,proposals,parse_label
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'tests/fixtures/evaluation/g5e2_development.json'
def baseline(clauses):
    # Fixed small polarity lexicon, same candidate filter, no oracle access.
    result=[]
    for c in clauses:
        q=c['quote'].lower().replace("’","'")
        if re.search(r"\b(?:incertaine?|inconnu|peut-être|pas encore|à vérifier|indéterminé)\b",q):v='UNKNOWN'
        elif re.search(r"\b(?:n'est pas|ne peut pas|indisponible|introuvable|illisible|effacée?|manque|disparu|absent)\b",q):v='FALSE'
        elif re.search(r"\b(?:lisible|disponible|présente?|retrouvé|accessible|vrai)\b",q):v='TRUE'
        else:v='ABSTAIN'
        result.append(json.dumps({'value':v}))
    return result
def score(expected,actual):
    a=Counter((x['code'],x['label']) for x in expected);b=Counter((x['code'],x['label']) for x in actual)
    return {'tp':sum((a&b).values()),'fp':sum((b-a).values()),'fn':sum((a-b).values()),'exact':a==b}
def evaluate(llm=None):
    dataset=json.loads(DATA.read_text(encoding='utf-8'));rows=[]
    for case in dataset['cases']:
        t=case['text'];cs=candidates(t,{'C1','C2','C3'});row={'id':case['id'],'expected':case['expected'],'candidate_count':len(cs)}
        for name in ('baseline','llm') if llm else ('baseline',):
            start=time.perf_counter();error=None
            try:
                raw=baseline(cs) if name=='baseline' else llm.infer(cs)['outputs'] if cs else []
                actual=[{'code':p['code'],'label':{True:'TRUE',False:'FALSE',None:'UNKNOWN'}[p['value']]} for p in proposals(t,cs,raw)]
            except Exception as e:actual=[];error=type(e).__name__
            row[name]={'actual':actual,**score(case['expected'],actual),'elapsed_ms':round((time.perf_counter()-start)*1000,2),'error':error}
            if error:row[name]['exact']=False
        rows.append(row)
    totals={}
    for name in ('baseline','llm') if llm else ('baseline',):
        a={k:sum(r[name][k] for r in rows) for k in ('tp','fp','fn','exact')};a['errors']=sum(r[name]['error'] is not None for r in rows)
        a['precision']=a['tp']/(a['tp']+a['fp']) if a['tp']+a['fp'] else None
        a['recall']=a['tp']/(a['tp']+a['fn']) if a['tp']+a['fn'] else None
        totals[name]=a
    return {'status':'DEVELOPMENT_EVALUATION_ONLY','cases':len(rows),'totals':totals,'rows':rows,'independent':False}
