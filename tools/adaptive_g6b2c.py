"""Read-only qualification planner, training vocabulary only.
Never issues checks, writes evidence, diagnoses physical faults or authorizes work.
"""
from collections import Counter
from pathlib import Path
import re,unicodedata
from packages.domain.decision import truth
from packages.domain.incident import stamp
from packages.application.service import reject
from tools.outage_history_g6b2b import analyze

NAMES={'C1':'Référence équipement lisible','C2':'Fiche de suivi disponible','C3':'Dossier alternatif disponible'}
QUESTIONS={'C1':'La référence de l’équipement est-elle lisible et confirmée dans le dossier ?','C2':'La fiche de suivi est-elle disponible ?','C3':'Le dossier alternatif est-il disponible ?'}

def plan(snapshot,projection,corpus,roles,at):
    """Only current, human-confirmed, visible evidence; no authorization result."""
    result={'incident_id':snapshot['incident_id'],'revision':snapshot['revision'],'state':snapshot['state'],
            'corpus_version':corpus['corpus_version'],'not_authorization':True,'training_only':True,'hypotheses':[], 'next':None}
    def next_step(kind,question,reason,code=None):
        result['next']={'kind':kind,'question':question,'reason':reason,'code':code};return result
    if snapshot['state']=='OPEN':return next_step('BEGIN','Ouvrir la qualification ?','Le signalement initial ne constitue pas une preuve.')
    if snapshot['state']!='QUALIFYING':return next_step('SERVER_WORKFLOW','Poursuivre le parcours serveur.','Aucune nouvelle qualification suggérée dans cet état.')
    asset=snapshot['asset_id'];context=snapshot['context'];scope=context['scope'];mode=context['mode']
    if asset=='UNKNOWN' or scope=='UNKNOWN' or mode=='UNKNOWN':
        return next_step('IDENTIFY_CONTEXT','Quel équipement exact et quel périmètre sont concernés ?','Confirmer le contexte documentaire ; ne pas déduire une identité du signalement.')
    if mode!='NORMAL':return next_step('EVALUATE','Faire évaluer le dossier.','Le mode déclaré n’est pas couvert par cette qualification de formation.')
    if projection['redacted_evidence_count']:return next_step('EVALUATE','Faire évaluer le dossier.','Certaines preuves ne sont pas visibles. Aucune conclusion de qualification ne sera déduite.')
    now=stamp(at)
    candidates=[p for p in corpus['procedures'] if p['status']=='PUBLISHED' and stamp(p['valid_from'])<=now and (not p['valid_to'] or now<stamp(p['valid_to'])) and asset in p['asset_ids'] and scope in p['allowed_scope'] and set(roles)&set(p['allowed_roles'])]
    if len(candidates)!=1:return next_step('EVALUATE','Faire évaluer le dossier.','Aucune référence documentaire unique visible pour ce contexte. Le moteur doit déterminer la suite.')
    p=candidates[0]
    rows=[r for r in projection['evidence'] if r['assertion_type']=='CONFIRMED' and r['status']=='ACTIVE' and r['context_current'] and r['human_confirmation']]
    states={}
    for predicate in p['predicates']:
        code=predicate['code'];state,ids=truth(rows,code);states[code]=state
        required=predicate['required_truth']
        result['hypotheses'].append({'code':code,'label':NAMES.get(code,code),'required_truth':required,'observed_truth':state,'assessment':'SUPPORTED' if state==required else 'UNDETERMINED' if state=='UNKNOWN' else 'CONFLICT' if state=='CONFLICT' else 'CONTRADICTED','evidence_ids':ids,'source_ref':p['source_ref']})
    if any(x=='CONFLICT' for x in states.values()):return next_step('REVIEW_CONFLICT','Des observations confirmées se contredisent.','Examiner leurs sources et retirer uniquement une confirmation erronée ; sinon demander l’évaluation serveur.')
    if any(x['assessment']=='CONTRADICTED' for x in result['hypotheses']):return next_step('EVALUATE','Faire évaluer les conditions non satisfaites.','Ne pas modifier une observation pour rendre une procédure applicable.')
    # C1 is a human report about information already available, not CHK-01/02.
    # C2/C3 never suggested as free checks: they must come from the G2 decision.
    if states.get('C1')=='UNKNOWN':
        pending=[r for r in projection['evidence'] if r['code']=='C1' and r['assertion_type']=='REPORTED' and r['status']=='ACTIVE' and r['context_current'] and not r['provenance_only'] and not any(x['code']=='C1' and x['value']==r['value'] for x in rows)]
        if pending:return next_step('REVIEW_REPORT','Relire et confirmer ou rejeter le signalement C1.','Un signalement non revu ne vaut pas confirmation.','C1')
        if any(r['code']=='C1' and r['value'] is None for r in rows):return next_step('WAIT_INFORMATION','La référence demeure inconnue.','Attendre une nouvelle information ou demander une évaluation ; aucune boucle de confirmation automatique.','C1')
        return next_step('REPORT_C1',QUESTIONS['C1'],'Consigner uniquement une information déjà disponible. Aucun geste sur l’équipement.','C1')
    return next_step('EVALUATE','Calculer la prochaine vérification admissible.','Le moteur G2 seul peut choisir une vérification, une procédure ou une escalade.')

def qualification(service,token,iid,revision):
    with service.db.transaction() as c:
        b=service.bound(c);actor,_=b.actor(c,token,'CHECK');i=b.load(c,iid,actor);s=i.snapshot()
        if revision!=s['revision']:reject(409,'STALE_REVISION')
        b.engine.current()
        return plan(s,service.projection(b,actor,i),b.engine.corpus,actor.roles,service.clock())

def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
def words(s):return set(re.findall(r'[^\W_]+',fold(s),re.UNICODE))

class History:
    """Local operator CSV, parsed once. All matches are informational."""
    def __init__(self,path=None):
        self.data=None
        if path is not None:
            f=Path(path)
            if f.stat().st_size>32*1024*1024:raise ValueError('CSV exceeds 32 MiB')
            self.data=analyze(f.read_bytes())
    def summary(self):
        if self.data is None:return {'status':'NOT_LOADED','not_authorization':True,'verified_repairs':0}
        d=self.data
        return {'status':'LOADED_OPERATOR_CSV','source':d['source'],'attribution':d['attribution'],'input_sha256':d['input_sha256'],'input_origin':d['input_origin'],'unique_rows':d['unique_rows'],'event_counts':d['event_counts'],'candidate_episode_count':len(d['candidate_episodes']),'possible_recurrence_count':len(d['possible_recurrence']),'verified_repairs':0,'not_authorization':True,'limitations':d['limitations']}
    def search(self,equipment='',reason=''):
        if not isinstance(equipment,str) or not isinstance(reason,str) or len(equipment)>128 or len(reason)>160:reject(422,'INVALID_HISTORY_QUERY')
        equipment=equipment.strip();query=words(reason)
        if not equipment and not query:reject(422,'HISTORY_QUERY_REQUIRED')
        if self.data is None:return {**self.summary(),'matches':0,'episodes':[]}
        found=[]
        for e in self.data['candidate_episodes']:
            if equipment and e['equipment']!=equipment:continue
            if query and not any(query<=words(r) for r in e['reported_reasons']):continue
            found.append(e)
        found.sort(key=lambda e:(e['last_observed_utc'],e['equipment'],e['reported_start_text']),reverse=True)
        return {**self.summary(),'matches':len(found),'limit':10,'episodes':[dict(e) for e in found[:10]],'match_kind':'EXACT_EQUIPMENT_AND_REPORTED_REASON_TOKENS','same_cause_inferred':False,'training_asset_link':False}

def history_access(service,token,iid,revision,history,equipment=None,reason=None):
    with service.db.transaction() as c:
        b=service.bound(c);actor,_=b.actor(c,token,'READ');i=b.load(c,iid,actor)
        if i.snapshot()['revision']!=revision:reject(409,'STALE_REVISION')
        return history.summary() if equipment is None and reason is None else history.search(equipment or '',reason or '')
