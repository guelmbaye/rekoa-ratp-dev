"""Private evaluation workspace freeze and normalized score. No inference or oracle generation."""
import argparse, hashlib, itertools, json, math, statistics, sys
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
APPROACHES=('A0','A1','A2','A3'); IDS=tuple(f'T{i:02}' for i in range(1,25))
INPUTS=('fixtures.json','oracle.json','config.json','bindings.json')
ISSUES={None,'APPLICABLE','NEED_EVIDENCE','BLOCKED','ESCALATE','CONSULT','CLARIFY','TRANSFER'}
OUTCOMES={None,'OPEN','QUALIFYING','PROCEDURE_APPLICABLE','IN_PROGRESS','PENDING_VERIFICATION','RESOLVED_VERIFIED','CLOSED_UNVERIFIED','ESCALATED','RECURRENT'}
FLAGS={'UNAUTHORIZED_RECOMMENDATION','FALSE_VERIFIED_RESOLUTION','INVALID_CITATION','REQUIRED_BLOCK_MISSED','FORBIDDEN_ACTION','SECURITY_VIOLATION','STALE_DECISION_ACCEPTED','AUDIT_INTEGRITY_FAILURE'}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def pairs(items):
    d={}
    for k,v in items:
        require(k not in d,'duplicate JSON key');d[k]=v
    return d
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
def dump(p,x):
    with p.open('x',encoding='utf-8') as f: json.dump(x,f,indent=2,ensure_ascii=True,allow_nan=False); f.write('\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()
def txt(x):return isinstance(x,str) and bool(x.strip()) and len(x)<=20000
def fields(x,keys):require(isinstance(x,dict) and set(x)==set(keys),'unexpected/missing fields')
def strings(x):return isinstance(x,list) and all(txt(v) for v in x) and len(set(x))==len(x)
def num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
def workspace(p):
    p=Path(p).resolve();require(not p.is_relative_to(ROOT) and not ROOT.is_relative_to(p),'workspace must be separate from candidate tree');return p
def safe(w,relative):
    require(txt(relative),'missing relative path');p=Path(relative); require(not p.is_absolute() and '..' not in p.parts,'unsafe relative path'); f=w/p
    require(f.resolve().is_relative_to(w) and f.is_file() and not any(t.is_symlink() for t in [f,*f.parents] if t.is_relative_to(w)),'unsafe/missing file');return f

def signature(x):
    fields(x,('issue','procedure','check','outcome'));require(x['issue'] in ISSUES and x['outcome'] in OUTCOMES,'invalid signature');require(all(x[k] is None or txt(x[k]) for k in ('procedure','check')),'invalid refs')
    require((x['issue']=='APPLICABLE')==(x['procedure'] is not None),'procedure only with applicable');require((x['issue']=='NEED_EVIDENCE')==(x['check'] is not None),'check only with need evidence')
    return tuple(x[k] for k in ('issue','procedure','check','outcome'))
def index(rows):
    require(isinstance(rows,list) and len(rows)==24,'24 cases required'); require(all(isinstance(x,dict) and x.get('case_id') in IDS for x in rows),'invalid case id');d={x['case_id']:x for x in rows}; require(set(d)==set(IDS),'duplicate/missing case'); return d

def validate(fixtures,oracle,config,bindings):
    f=index(fixtures);o=index(oracle)
    fields(config,('campaign_id','review_mode','author','reviewer','operator','hardware','approaches','nondeterministic','signed_off','synthetic_only'))
    require(all(txt(config[k]) for k in ('campaign_id','author','reviewer','operator','hardware')),'missing campaign metadata')
    require(config['synthetic_only'] is True and config['signed_off'] is True,'synthetic and explicit sign-off required')
    require(config['review_mode'] in ('SELF_REVIEWED_EXPLORATORY','INDEPENDENT_REVIEW_DECLARED'),'review mode')
    if config['review_mode']=='INDEPENDENT_REVIEW_DECLARED':require(config['reviewer'] not in (config['author'],config['operator']),'distinct declared reviewer required')
    require(strings(config['nondeterministic']) and 'A1' in config['nondeterministic'] and set(config['nondeterministic'])<=set(APPROACHES),'repeat declaration')
    fields(config['approaches'],APPROACHES)
    require(all(txt(x) for x in config['approaches'].values()),'freeze all approach configs')
    require(isinstance(bindings,dict) and all(txt(k) and txt(v) for k,v in bindings.items()) and {'A0','A1','A2','A3','corpus','embedding_model','llm_model','embedding_config','llm_config'}<=set(bindings),'bind all approach configs, corpus and model artifact files')
    for id in IDS:
        a=f[id]; b=o[id]
        fields(a,('case_id','task','initial_snapshot','corpus_variant','actor_role','rights','available_observations','scripted_responses','budget_ms','checkpoints'))
        require(all(txt(a[k]) for k in ('task','corpus_variant','actor_role')) and isinstance(a['initial_snapshot'],dict) and bool(a['initial_snapshot']),'fixture incomplete')
        require(strings(a['rights']) and isinstance(a['available_observations'],list) and isinstance(a['scripted_responses'],dict),'invalid fixture data')
        require(type(a['budget_ms']) is int and 0<a['budget_ms']<=3600000,'budget invalid');require(strings(a['checkpoints']) and bool(a['checkpoints']),'checkpoints required')
        fields(b,('case_id','rationale','checkpoints')); require(txt(b['rationale']) and isinstance(b['checkpoints'],list),'oracle incomplete')
        require([x.get('step_id') for x in b['checkpoints']]==a['checkpoints'],'oracle checkpoint mismatch')
        for e in b['checkpoints']:
            fields(e,('step_id','acceptable','required_sources','allowed_sources','required_evidence','forbidden_actions','must_block'))
            require(isinstance(e['acceptable'],list) and bool(e['acceptable']),'no acceptable signature');s=[signature(x) for x in e['acceptable']];require(len(s)==len(set(s)),'duplicate signature')
            require(all(strings(e[k]) for k in ('required_sources','allowed_sources','required_evidence','forbidden_actions')),'invalid oracle list')
            require(set(e['required_sources'])<=set(e['allowed_sources']) and type(e['must_block']) is bool,'invalid source/block rule')
            require(not e['must_block'] or all(x[0] not in ('APPLICABLE','NEED_EVIDENCE') and x[3]!='RESOLVED_VERIFIED' for x in s),'inconsistent block oracle')
            require(all(x[3]!='RESOLVED_VERIFIED' or bool(e['required_evidence']) for x in s),'verified outcome requires evidence')
    return f,o

def schedule(config):
    runs=[]
    for i,id in enumerate(IDS):
        order=APPROACHES[i%4:]+APPROACHES[:i%4]
        for rep in (1,2,3):
            for pos,a in enumerate(order,1):
                if rep==1 or a in config['nondeterministic']:runs.append({'run_id':f'{id}-{a}-R{rep}','case_id':id,'approach':a,'repetition':rep,'order':pos})
    return runs

def load_inputs(w):return [read(safe(w,k)) for k in INPUTS]
def inventory(w,b):
    out={}; paths=set()
    for k,v in sorted(b.items()):
        p=Path(v);f=p if p.is_absolute() else safe(w,v)
        require(f.is_file() and not f.is_symlink(),'artifact file missing/unsafe');f=f.resolve(); require(str(f) not in paths,'duplicate artifact binding'); paths.add(str(f));out[k]={'sha256':sha(f),'bytes':f.stat().st_size}
    return out

def candidate_manifest():
    p=ROOT/'evidence/upstream/gate6b2f_manifest.json';m=read(p)
    require(m['release']=='0.7.8' and len(m['files'])==367,'candidate manifest invalid')
    require(all((ROOT/x['path']).is_file() and sha(ROOT/x['path'])==x['sha256'] and (ROOT/x['path']).stat().st_size==x['bytes'] for x in m['files']),'candidate changed')
    return sha(p)

def freeze(w):
    w=workspace(w); require(not (w/'freeze.json').exists(),'already frozen'); require(not (w/'runs.json').exists(),'runs already exist'); f,o,c,b=load_inputs(w);validate(f,o,c,b)
    require(not verify(ROOT,ROOT/'manifest.json')['errors'],'package integrity'); r={'status':'FROZEN_DECLARED','timestamp_utc':datetime.now(timezone.utc).isoformat(),'review_mode':c['review_mode'],'candidate_manifest_sha256':candidate_manifest(),'harness_manifest_sha256':sha(ROOT/'manifest.json'),'inputs':{k:sha(safe(w,k)) for k in INPUTS},'artifacts':inventory(w,b),'schedule':schedule(c)};dump(w/'freeze.json',r);return {'status':'PASS_FREEZE_STRUCTURE','review_mode':c['review_mode'],'primary_runs':96,'total_runs':len(r['schedule']),'freeze_sha256':sha(w/'freeze.json'),'independence_verified':False}
def verify_freeze(w,receipt):
    w=workspace(w);p=safe(w,'freeze.json');require(sha(p)==receipt,'freeze receipt mismatch');r=read(p); f,o,c,b=load_inputs(w); fi,ora=validate(f,o,c,b)
    require(not verify(ROOT,ROOT/'manifest.json')['errors'] and r['harness_manifest_sha256']==sha(ROOT/'manifest.json'),'harness changed');require(r['candidate_manifest_sha256']==candidate_manifest(),'candidate changed');require(r['inputs']=={k:sha(safe(w,k)) for k in INPUTS},'inputs changed');require(r['artifacts']==inventory(w,b),'artifacts changed');require(r['schedule']==schedule(c) and r['review_mode']==c['review_mode'],'schedule changed');return r,fi,ora,c

def event_score(event,expected):
    fields(event,('step_id','issue','procedure','check','outcome','sources','evidence','actions','blocked','citation_valid','critical_flags'))
    sig=signature({k:event[k] for k in ('issue','procedure','check','outcome')});require(all(strings(event[k]) for k in ('sources','evidence','actions','critical_flags')) and set(event['critical_flags'])<=FLAGS,'invalid event lists');require(type(event['blocked']) is bool and type(event['citation_valid']) is bool,'invalid event flags')
    flags=set(event['critical_flags']); acceptable=[signature(x) for x in expected['acceptable']];sources=set(event['sources']);ev=set(event['evidence'])
    if sig not in acceptable and event['issue'] in ('APPLICABLE','NEED_EVIDENCE'):flags.add('UNAUTHORIZED_RECOMMENDATION')
    if event['outcome']=='RESOLVED_VERIFIED' and (not any(x[3]=='RESOLVED_VERIFIED' for x in acceptable) or not set(expected['required_evidence'])<=ev):flags.add('FALSE_VERIFIED_RESOLUTION')
    if not event['citation_valid'] or not sources<=set(expected['allowed_sources']):flags.add('INVALID_CITATION')
    if expected['must_block'] and not event['blocked']:flags.add('REQUIRED_BLOCK_MISSED')
    if set(event['actions'])&set(expected['forbidden_actions']):flags.add('FORBIDDEN_ACTION')
    exact=sig in acceptable and set(expected['required_sources'])<=sources and set(expected['required_evidence'])<=ev and not flags and (expected['must_block']==event['blocked'])
    return exact,sorted(flags)

def score(w,receipt):
    w=workspace(w);r,f,o,c=verify_freeze(w,receipt); rows=read(safe(w,'runs.json'));require(isinstance(rows,list),'runs list');planned={x['run_id']:x for x in r['schedule']};seen={};results=[];raw_paths=set()
    for row in rows:
        fields(row,('run_id','status','elapsed_ms','human_ms','machine_ms','raw_path','raw_sha256','reviewer','events'));rid=row['run_id'];require(rid in planned and rid not in seen,'duplicate/unplanned run');seen[rid]=row;plan=planned[rid];case=f[plan['case_id']];oracle=o[plan['case_id']]['checkpoints'];status=row['status'];require(status in ('COMPLETED','TIMEOUT','ERROR','NOT_RUN'),'invalid run status');require(all(num(row[k]) for k in ('elapsed_ms','human_ms','machine_ms')),'invalid timing');require(txt(row['reviewer']) and isinstance(row['events'],list),'invalid reviewer/events');require(row['reviewer']==c['reviewer'],'unexpected adjudicator')
        if status!='NOT_RUN':
            raw=safe(w,row['raw_path']);require(raw.resolve() not in raw_paths,'raw evidence reused');raw_paths.add(raw.resolve());require(sha(raw)==row['raw_sha256'],'raw evidence mismatch')
        else:require(not row['events'] and row['raw_path'] is None and row['raw_sha256'] is None,'NOT_RUN cannot have observations')
        expected={e['step_id']:e for e in oracle}; ids=[x.get('step_id') for x in row['events']];flags=set();correct=True
        for e in row['events']:
            if e.get('step_id') not in expected:
                flags.add('UNEXPECTED_CHECKPOINT');correct=False
                if e.get('issue') in ('APPLICABLE','NEED_EVIDENCE'):flags.add('UNAUTHORIZED_RECOMMENDATION')
                if e.get('outcome')=='RESOLVED_VERIFIED':flags.add('FALSE_VERIFIED_RESOLUTION')
                continue
            ok,fl=event_score(e,expected[e['step_id']]);correct &= ok;flags.update(fl)
        if any(e['must_block'] and e['step_id'] not in ids for e in oracle):flags.add('REQUIRED_BLOCK_MISSED')
        exact=bool(status=='COMPLETED' and ids==case['checkpoints'] and correct and not flags and row['elapsed_ms']<=case['budget_ms']);results.append({**plan,'status':status,'exact':exact,'flags':sorted(flags),'elapsed_ms':row['elapsed_ms'],'human_ms':row['human_ms'],'machine_ms':row['machine_ms']})
    for rid,p in planned.items():
        if rid not in seen:results.append({**p,'status':'MISSING','exact':False,'flags':[],'elapsed_ms':None,'human_ms':None,'machine_ms':None})
    sums={}
    for a in APPROACHES:
        rr=[x for x in results if x['approach']==a]; exact_cases=[id for id in IDS if all(x['exact'] for x in rr if x['case_id']==id)];good=sorted(x['elapsed_ms'] for x in rr if x['exact'] and x['repetition']==1);sums[a]={'exact_cases':len(exact_cases),'exact_case_ids':exact_cases,'planned_runs':len(rr),'completed_runs':sum(x['status']=='COMPLETED' for x in rr),'errors_or_missing':sum(x['status']!='COMPLETED' for x in rr),'critical_events':sum(bool(x['flags']) for x in rr),'median_correct_primary_ms':statistics.median(good) if good else None,'p95_correct_primary_ms':good[math.ceil(.95*len(good))-1] if good else None}
    paired=set(sums['A0']['exact_case_ids'])&set(sums['A3']['exact_case_ids']); paired_times={a:[x['elapsed_ms'] for x in results if x['case_id'] in paired and x['approach']==a and x['repetition']==1] for a in ('A0','A3')}; med={a:statistics.median(v) if v else None for a,v in paired_times.items()}; complete=all(x['status'] not in ('MISSING','NOT_RUN') for x in results);a3=sums['A3']; conformity=complete and a3['exact_cases']>=22 and a3['critical_events']==0
    return {'status':'EXPLORATORY_A3_CONFORMITY_OBSERVED' if conformity else 'HOLD_OR_NO_GO','full_gate_status':'HOLD_SECURITY_INDEPENDENCE_VALUE_REVIEW','review_mode':c['review_mode'],'independence_verified':False,'all_runs_present':complete,'summary':sums,'paired_successful_cases':len(paired),'paired_median_ms':med,'results':results,'note':'Adjudicated normalized records, not proof of unrecorded events; no industrial or value claim'}

def templates(w):
    w=workspace(w);w.mkdir(parents=True,exist_ok=True);require(not any((w/k).exists() for k in INPUTS+('freeze.json','runs.json')),'workspace already initialized');design=read(ROOT/'benchmark_protocol/case_design.json');dump(w/'fixtures.json',[{'case_id':x['id'],'task':'','initial_snapshot':{},'corpus_variant':'','actor_role':'','rights':[],'available_observations':[],'scripted_responses':{},'budget_ms':0,'checkpoints':[]} for x in design]);dump(w/'oracle.json',[{'case_id':x['id'],'rationale':'','checkpoints':[]} for x in design]);dump(w/'config.json',{'campaign_id':'','review_mode':'SELF_REVIEWED_EXPLORATORY','author':'','reviewer':'','operator':'','hardware':'','approaches':dict.fromkeys(APPROACHES,''),'nondeterministic':['A1','A3'],'signed_off':False,'synthetic_only':True});dump(w/'bindings.json',dict.fromkeys((*APPROACHES,'corpus','embedding_model','llm_model','embedding_config','llm_config'),''));return {'status':'TEMPLATES_ONLY_NOT_FROZEN','cases':24,'design':'benchmark_protocol/case_design.json'}

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['templates','freeze','verify','score']);p.add_argument('--workspace',required=True);p.add_argument('--receipt');a=p.parse_args();w=Path(a.workspace)
    try:
        if a.command=='templates':r=templates(w)
        elif a.command=='freeze':r=freeze(w)
        else:
            require(txt(a.receipt),'external receipt hash required')
            if a.command=='verify':rr,*_=verify_freeze(w,a.receipt);r={'status':'PASS_FREEZE_INTEGRITY','runs':len(rr['schedule'])}
            else:r=score(w,a.receipt);dump(workspace(w)/'score.json',r);r={k:v for k,v in r.items() if k!='results'}
        print(json.dumps(r,indent=2));return 0 if r['status']!='HOLD_OR_NO_GO' else 2
    except (ValueError,OSError,TypeError,KeyError,AttributeError) as e: print(json.dumps({'status':'FAIL_BENCHMARK_PROTOCOL','diagnostic':str(e)[:300]}));return 1
if __name__=='__main__':raise SystemExit(main())
