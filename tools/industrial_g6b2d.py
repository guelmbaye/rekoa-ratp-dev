"""Informational symptom reasoning, never physical instructions or G2 evidence.
Input consists of explicitly attributed reports, not independently verified facts.
No writes, no automatic conversion to procedure guards, no probability of failure.
"""
from pathlib import Path
import json,hashlib
from collections import Counter
from packages.application.service import reject
from tools.adaptive_g6b2c import words
ROOT=Path(__file__).resolve().parents[1]
KB=ROOT/'industrial_knowledge/elevator_v1.json'
VALUES={'PRESENT','ABSENT_REPORTED','UNKNOWN'}
ORIGINS={'OPERATOR_REPORT','TECHNICIAN_REPORT','DOCUMENT_REPORT'}

def knowledge():
    raw=KB.read_bytes();return json.loads(raw),hashlib.sha256(raw).hexdigest()

def reason(body):
    d,digest=knowledge();qs={q['id']:q for q in d['questions']}
    if not isinstance(body,dict) or set(body)!={'revision','family','observations'} or type(body['revision']) is not int or body['revision']<0 or body['family']!='ELEVATOR' or not isinstance(body['observations'],list) or len(body['observations'])>24:reject(422,'INVALID_TECHNICAL_INPUT')
    rows={k:[] for k in qs};seen=set()
    for x in body['observations']:
        if not isinstance(x,dict) or set(x)!={'id','question','value','origin','reference'} or any(not isinstance(v,str) for v in x.values()):reject(422,'INVALID_TECHNICAL_OBSERVATION')
        if not x['id'].strip() or len(x['id'])>80 or x['id'] in seen or x['question'] not in qs or x['value'] not in VALUES or x['origin'] not in ORIGINS or not x['reference'].strip() or len(x['reference'])>500:reject(422,'INVALID_TECHNICAL_OBSERVATION')
        seen.add(x['id']);rows[x['question']].append(dict(x))
    def state(k):
        s={r['value'] for r in rows[k]}-{'UNKNOWN'}
        return 'CONFLICT' if len(s)>1 else next(iter(s)) if s else 'UNKNOWN'
    states={k:state(k) for k in qs}
    result={'knowledge_version':d['version'],'knowledge_sha256':digest,'revision':body['revision'],'family':'ELEVATOR','observations':body['observations'],'states':states,'hypotheses':[], 'operational_authorization':False,'cause_confirmed':False,'evidence_written':False,'draft_only':True,'next':None}
    for h in d['domains']:
        status={'PRESENT':'SUPPORTED_BY_REPORT','ABSENT_REPORTED':'NOT_REPORTED_PRESENT','UNKNOWN':'UNDETERMINED','CONFLICT':'CONFLICT'}[states[h['question']]]
        result['hypotheses'].append({**h,'status':status,'report_ids':[r['id'] for r in rows[h['question']]],'source_record':d['sources'][h['source']]})
    result['hypotheses'].sort(key=lambda h:({'CONFLICT':0,'SUPPORTED_BY_REPORT':1,'UNDETERMINED':2,'NOT_REPORTED_PRESENT':3}[h['status']],h['id']))
    def step(kind,question=None,message=''):
        result['next']={'kind':kind,'question':qs[question] if question else None,'message':message};return result
    # Safety question precedes all other diagnostic suggestions. Missing information is not safe.
    if not rows['safety']:return step('QUESTION','safety','Consulter uniquement le signalement déjà disponible.')
    if states['safety']!='ABSENT_REPORTED':return step('SAFETY_REVIEW',message='Danger mentionné, contradictoire ou non établi. Orienter vers le canal d’urgence ou le responsable habilité selon les procédures locales. Aucune intervention ni remise en service proposée.')
    conflict=next((k for k in qs if states[k]=='CONFLICT'),None)
    if conflict:return step('REVIEW_CONFLICT',conflict,'Clarifier les comptes rendus contradictoires ; ne pas supposer une cause.')
    if states['level']=='PRESENT' or states['stop']=='PRESENT':return step('SAFETY_REVIEW',message='Anomalie de nivellement ou arrêt inattendu signalé. Faire examiner le dossier par le spécialiste habilité selon les règles locales ; aucune remise en service proposée.')
    # After a door, supply or noise report, prioritize the reported unexpected-stop context.
    order=['stop','door','power','noise','level'] if any(states[k]=='PRESENT' for k in ('door','power','noise')) else ['door','power','noise','level','stop']
    # No repeated prompt for an explicit unknown. Ask only about existing records.
    pending=next((k for k in order if not rows[k]),None)
    if pending:return step('QUESTION',pending,'Renseigner uniquement une information disponible ; inconnu est une réponse valide.')
    return step('TECHNICAL_REVIEW',message='Synthèse des pistes à transmettre au spécialiste habilité. Aucune cause certaine, aucune vérification physique ni autorisation. Les procédures locales restent nécessaires.')

def inspect(service,token,iid,body):
    with service.db.transaction() as c:
        b=service.bound(c);actor,_=b.actor(c,token,'CHECK');i=b.load(c,iid,actor);s=i.snapshot()
        if not isinstance(body,dict) or type(body.get('revision')) is not int:reject(422,'INVALID_TECHNICAL_INPUT')
        if body['revision']!=s['revision']:reject(409,'STALE_REVISION')
        if s['state'] not in ('OPEN','QUALIFYING'):reject(409,'TECHNICAL_REVIEW_NOT_AVAILABLE')
        b.engine.current();r=reason(body);r.update(incident_id=iid,asset_id=s['asset_id'],context=s['context'],actor_id=actor.actor_id,entitlement_revision=actor.entitlement_revision)
        return r

# Literal token mentions only; do not infer physical causes from public feed strings.
REASON_TERMS={'DOOR':{'door','doors'},'POWER':{'power','electric','electrical','electricity'},'MOTION':{'mechanical','noise'},'LEVEL':{'leveling','levelling'},'INVESTIGATION':{'investigation'}}
def history_mentions(history):
    if history.data is None:return {'status':'NOT_LOADED','not_authorization':True,'cause_confirmed':False}
    counts=Counter();examples={};unclassified=0
    for e in history.data['candidate_episodes']:
        matched=set()
        for r in e['reported_reasons']:
            for k,terms in REASON_TERMS.items():
                if terms&words(r):
                    matched.add(k);examples.setdefault(k,[])
                    if r not in examples[k] and len(examples[k])<4:examples[k].append(r)
        counts.update(matched)
        if not matched:unclassified+=1
    return {'status':'LOADED_OPERATOR_CSV','source':history.data['source'],'input_sha256':history.data['input_sha256'],'episodes':len(history.data['candidate_episodes']),'mention_counts':dict(counts),'examples':examples,'unclassified':unclassified,'nonexclusive':True,'not_authorization':True,'cause_confirmed':False,'verified_repairs':0}
