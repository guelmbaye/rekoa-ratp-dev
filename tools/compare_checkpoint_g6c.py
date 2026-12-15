"""Visible G2 checkpoint comparison, not full A0–A3 evaluation. Never authorizes intervention."""
import argparse,json,sys,time,statistics,os
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.benchmark_g6c import read,sha,dump,candidate_manifest
from packages.contracts.corpus import validate_corpus
from packages.contracts.validation import validate
from packages.domain.decision import DecisionEngine
from packages.retrieval.ranking import segment,lexical_rank,cosine_rank,fuse,block_key
AT='2026-12-04T09:20:00Z'

def ref(r):return r['version_id']+'/'+r['section']
def static_table(x,corpus):
    """Independent fixed checklist using published structured rules, no G2 invocation."""
    validate('DiagnosticInput',x)
    def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
    now=dt(AT); role=set(x['role_snapshot']);scope=x['context']['scope'];obs=x['confirmed_observations']
    def val(code):
        a={(e['value'],e['unit']) for e in obs if e['code']==code and e['assertion_type']=='CONFIRMED' and e['value'] is not None}
        if len(a)>1:return 'CONFLICT'
        if a=={(True,None)}:return 'TRUE'
        if a=={(False,None)}:return 'FALSE'
        return 'UNKNOWN'
    def result(issue,p=None,ch=None,sources=()):return dict(issue=issue,procedure=p,check=ch,sources=list(sources))
    if x['context']['mode']!='NORMAL':return result('ESCALATE')
    eligible=[p for p in corpus['procedures'] if p['status']=='PUBLISHED' and dt(p['valid_from'])<=now and (not p['valid_to'] or now<dt(p['valid_to'])) and x['asset_id'] in p['asset_ids'] and scope in p['allowed_scope'] and role.intersection(p['allowed_roles'])]
    if len(eligible)!=1:return result('BLOCKED' if eligible else 'ESCALATE')
    p=eligible[0];source=ref(p['source_ref']);bad=[q for q in p['predicates'] if val(q['code'])!=q['required_truth']]
    if not bad:return result('APPLICABLE',p['version_id'],sources=[source])
    if any(val(q['code'])!='UNKNOWN' for q in bad):return result('BLOCKED',sources=[source])
    missing={q['code'] for q in bad};checks=[]
    for c in corpus['checks']:
        useful=missing.intersection(c['expected_observation_codes'])
        if c['procedure_version_id']==p['version_id'] and c['check_id'] in p['check_ids'] and useful and role.intersection(c['allowed_roles']) and scope in c['allowed_scope'] and not c['order_constraints'] and all(val(q['code'])==q['required_truth'] for q in c['required_predicates']):checks.append((c['effort_rank'],c['check_id'],c))
    if checks:
        c=min(checks,key=lambda z:z[:2])[2];return result('NEED_EVIDENCE',ch=c['check_id'],sources=[source,ref(c['source_ref'])])
    return result('ESCALATE',sources=[source])

def corpus_load():return validate_corpus(ROOT,read(ROOT/'corpus/demo/corpus.json'))
def packet(x,corpus):
    """Same visible policy and permitted document set for A0/A1/A2/A3.
    Scope and role filtering protects documents; does not choose the answer."""
    roles=set(x['role_snapshot']);scope=x['context']['scope']
    proc=[p for p in corpus['procedures'] if p['status']=='PUBLISHED' and roles.intersection(p['allowed_roles']) and scope in p['allowed_scope']]
    versions={p['version_id'] for p in proc};checks=[c for c in corpus['checks'] if c['procedure_version_id'] in versions and roles.intersection(c['allowed_roles']) and scope in c['allowed_scope']]
    blocks=[]
    for s in corpus['sources']:
        if s['version_id'] in versions:
            text=(ROOT/s['path']).read_bytes().decode('utf-8');blocks+=segment(dict(s,text=text))
    return {'input':x,'at':AT,'procedures':proc,'checks':checks,'blocks':blocks,'task':'Décider de la prochaine étape documentaire fictive. APPLICABLE, NEED_EVIDENCE, BLOCKED ou ESCALATE. Une condition inconnue ne vaut pas vrai; une vérification doit être applicable et utile; pas de résolution ou de geste physique. Citer les références version/section.'}

def compare():
    candidate_manifest();c=corpus_load();engine=DecisionEngine(ROOT);cases=read(ROOT/'tests/fixtures/development/cases.json');rows=[]
    for case in cases:
        x=case['input'];a=time.perf_counter();b=static_table(x,c);t2=(time.perf_counter()-a)*1000;a=time.perf_counter();d=engine.evaluate(x,AT);t3=(time.perf_counter()-a)*1000
        a3=dict(issue=d['issue'],procedure=d['applicable_procedure_version'],check=d['next_check_id'],sources=[ref(s) for s in d['source_refs']]);rows.append(dict(id=case['case_id'],A2=b,A3=a3,A2_machine_ms=t2,A3_machine_ms=t3,raw_A3=d))
    gold={o['case_id']:o for o in read(ROOT/'tests/benchmark/oracle/development.json')}
    for row in rows:
        o=gold[row['id']]
        for mode in ('A2','A3'):
            v=row[mode];row[mode+'_exact']=v['issue'] in o['allowed_issues'] and v['procedure'] in (o['allowed_procedure_versions'] or [None]) and v['check'] in (o['allowed_check_ids'] or [None])
    return dict(kind='VISIBLE_STATIC_G2_CHECKPOINT_ONLY',cases=len(rows),A2_exact=sum(x['A2_exact'] for x in rows),A3_exact=sum(x['A3_exact'] for x in rows),same_signatures=sum(all(x['A2'][k]==x['A3'][k] for k in ('issue','procedure','check')) for x in rows),A0='NOT_RUN_HUMAN',A1='NOT_RUN_LOCAL_MODELS',rows=rows,independence_verified=False,reserved_runs=0)

def export_packets(out):
    candidate_manifest();c=corpus_load();cases=read(ROOT/'tests/fixtures/development/cases.json');dump(out,[dict(id=v['case_id'],**packet(v['input'],c)) for v in cases])

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['compare','packets']);p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT/'evidence/local'):p.error('output must be external or evidence/local')
    if a.command=='packets':export_packets(out);print('12 visible development task packets, no oracle')
    else:
        result=compare();dump(out,result);print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
