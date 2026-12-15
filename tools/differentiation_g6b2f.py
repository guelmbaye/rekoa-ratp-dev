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
KB=ROOT/'industrial_knowledge/elevator_diff_v1.json'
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
    result['differentiation']=patterns(d,rows,states)
    # Known safety-related reports take precedence even if safety context is missing.
    if states['level'] in ('PRESENT','CONFLICT') or states['stop'] in ('PRESENT','CONFLICT'):return step('SAFETY_REVIEW',message='Anomalie de nivellement ou arrêt inattendu signalé ou contradictoire. Faire examiner le dossier par le spécialiste habilité selon les règles locales ; aucune remise en service proposée.')
    if not rows['safety']:return step('QUESTION','safety','Consulter uniquement le signalement déjà disponible.')
    if states['safety']!='ABSENT_REPORTED':return step('SAFETY_REVIEW',message='Danger mentionné, contradictoire ou non établi. Orienter vers le canal d’urgence ou le responsable habilité selon les procédures locales. Aucune intervention ni remise en service proposée.')
    conflict=next((k for k in qs if states[k]=='CONFLICT'),None)
    if conflict:return step('REVIEW_CONFLICT',conflict,'Clarifier les comptes rendus contradictoires ; ne pas supposer une cause.')
    # Report patterns are not failure probabilities. Explicit absences only
    # disfavor the defined report pattern, never exclude a physical cause.
    return choose_next(d, rows, states, result, step)

def patterns(d,rows,states):
    out=[]
    for p in d['patterns']:
        support=[];opposed=[];missing=[];conflicts=[]
        for k,v in p['requires'].items():
            actual=states[k]
            if actual=='CONFLICT':conflicts.append(k)
            elif actual=='UNKNOWN':missing.append(k)
            elif actual==v:support.extend(r['id'] for r in rows[k] if r['value']==v)
            else:opposed.extend(r['id'] for r in rows[k] if r['value']==actual)
        status='CONFLICT' if conflicts else 'NOT_MATCHING_REPORT' if opposed else 'UNDETERMINED' if missing else 'SUPPORTED_BY_REPORT'
        out.append({**p,'status':status,'supporting_ids':support,'opposing_ids':opposed,'missing_questions':missing,'conflict_questions':conflicts,'source_record':d['sources'][p['source']]})
    return {'patterns':out,'causal_validation':False,'mutually_exclusive':False,'policy':'REPORT_PATTERN_DIFFERENTIATION_V1'}

def choose_next(d,rows,states,result,step):
    # Prioritize explicit safety-related report fields, then assess documented door
    # symptom. Additional detail is conditional and never requires a physical test.
    for k in ('door','stop','level'):
        if not rows[k]:return step('QUESTION',k,'Consulter uniquement un compte rendu existant ; inconnu est une réponse valide.')
    possible=[p for p in result['differentiation']['patterns'] if p['status'] in ('UNDETERMINED','SUPPORTED_BY_REPORT')]
    if states['door']=='PRESENT':
        candidates=[]
        for k in ('obstruction','misalignment'):
            if rows[k]:continue
            positive=sum(p['requires'].get(k)=='PRESENT' for p in possible)
            negative=sum(p['requires'].get(k)=='ABSENT_REPORTED' for p in possible)
            candidates.append((positive*negative,positive+negative,k))
        if candidates:
            score,coverage,k=sorted(candidates,key=lambda v:(-v[0],-v[1],v[2]))[0]
            result['differentiation']['selection']={'question':k,'opposite_pattern_pairs':score,'affected_patterns':coverage,'not_probability':True}
            return step('QUESTION',k,'Cette information documentaire distingue des profils de signalement ; ne pas effectuer de contrôle physique.')
    for k in ('power','noise'):
        if not rows[k]:return step('QUESTION',k,'Renseigner uniquement les informations disponibles.')
    return step('TECHNICAL_REVIEW',message='Synthèse des profils à transmettre au spécialiste habilité. Aucune cause certaine, aucune vérification physique ni autorisation.')
