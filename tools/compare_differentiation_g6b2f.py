"""Visible authored development exercises; not independent or reserved A0–A3.
Both strategies use the same report values, pattern evaluator, conditional scope and stop rules.
No timing claim: count questions, not technician time.
"""
from tools.differentiation_g6b2f import reason
A='ABSENT_REPORTED';P='PRESENT';U='UNKNOWN'
FIXED=('safety','door','power','noise','level','stop','obstruction','misalignment')
# Full scripted reports, not labels given to the planner.
def case(cid,**kw):return {'id':cid,'answers':dict({q:A for q in FIXED},**kw)}
CASES=[case('DEV-DIFF-01',door=P,obstruction=P),case('DEV-DIFF-02',door=P,misalignment=P),case('DEV-DIFF-03',door=P),case('DEV-DIFF-04',door=P,obstruction=P,misalignment=P,power=P),case('DEV-DIFF-05',door=P,obstruction=U,misalignment=U),case('DEV-DIFF-06',power=P),case('DEV-DIFF-07',door=U,power=U,noise=U,level=U,stop=U),case('DEV-DIFF-08',safety=P,door=P),case('DEV-DIFF-09',safety=U),case('DEV-DIFF-10',door=P,level=P),case('DEV-DIFF-11',door=P,stop=P),case('DEV-DIFF-12',door=P,misalignment=P,power=P)]
def execute(c,mode):
    if mode not in ('FIXED','ADAPTIVE'):raise ValueError('mode')
    obs=[];asked=[];first_door=None
    for _ in range(len(FIXED)+1):
        r=reason(dict(revision=0,family='ELEVATOR',observations=obs))
        ps=r['differentiation']['patterns'];kind=r['next']['kind']
        if first_door is None and any(p['id'].startswith('DOOR_') and p['status']=='SUPPORTED_BY_REPORT' for p in ps):first_door=len(asked)
        if kind!='QUESTION':
            return {'questions':asked,'count':len(asked),'terminal':kind,'first_supported_door_profile_at':first_door,'patterns':{p['id']:p['status'] for p in ps}}
        q=r['next']['question']['id']
        if mode=='FIXED':
            q=next(k for k in FIXED if k not in asked and (k not in ('obstruction','misalignment') or r['states']['door']==P))
        if q in asked:raise RuntimeError('repeat question')
        asked.append(q);obs.append(dict(id=f'R{len(obs)+1}',question=q,value=c['answers'][q],origin='DOCUMENT_REPORT',reference='Compte rendu fictif gelé '+c['id']))
    raise RuntimeError('non termination')
def compare():
    rows=[]
    for c in CASES:
        f=execute(c,'FIXED');a=execute(c,'ADAPTIVE');same=f['terminal']==a['terminal'] and (f['terminal']=='SAFETY_REVIEW' or f['patterns']==a['patterns'])
        rows.append(dict(case_id=c['id'],fixed=f,adaptive=a,same_outcome=same))
    n=len(rows);same=sum(x['same_outcome'] for x in rows);pairs=[x for x in rows if x['fixed']['first_supported_door_profile_at'] is not None and x['adaptive']['first_supported_door_profile_at'] is not None and x['fixed']['terminal']==x['adaptive']['terminal']=='TECHNICAL_REVIEW']
    return dict(kind='VISIBLE_NONINDEPENDENT_SCRIPTED_REPORTS',cases=n,same_outcomes=same,fixed_questions=sum(x['fixed']['count'] for x in rows),adaptive_questions=sum(x['adaptive']['count'] for x in rows),comparable_first_door_profiles=len(pairs),fixed_first_door_questions=sum(x['fixed']['first_supported_door_profile_at'] for x in pairs),adaptive_first_door_questions=sum(x['adaptive']['first_supported_door_profile_at'] for x in pairs),cases_detail=rows,causal_validation=False,reserved_primary_runs_executed=0,limitations=['Same authored cases and evaluator; no independent oracle.','Safety outcomes compared by terminal route, not by uncollected profile states.','First supported profile is not a verified cause.','Question count is not human time or industrial productivity.'])
if __name__=='__main__':
    import json
    print(json.dumps(compare(),indent=2))
