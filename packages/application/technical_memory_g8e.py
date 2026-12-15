"""Governed informational assessment snapshots. No G2 evidence or authority.
Uses existing document lifecycle and shared DB transaction mutex. Hash chain detects
accidental corruption, not malicious privileged database administrators.
"""
import json
from packages.application.service import reject, dump
from packages.contracts.validation import canonical_digest
from tools.industrial_knowledge_g8e import knowledge, reason

DOC='INFO-KB-ELEVATOR-DIFF'
LIMIT=100

def publication_body(version=2):
    kb,h=knowledge();qs={q['id']:q for q in kb['questions']}
    sections=['[S1]\nSynthèse informative de formation, pas une procédure. SHA-256 du modèle : '+h]
    for n,group in enumerate((kb['patterns'][:4],kb['patterns'][4:]),2):
        lines=[]
        for p in group:
            source=kb['sources'][p['source']]
            criteria=' ; '.join(qs[k]['label']+' : '+('mentionné' if v=='PRESENT' else 'explicitement absent') for k,v in p['requires'].items())
            lines.append(p['label']+' — '+criteria+' — '+p['limit']+' — '+source['publisher']+' · '+p['section']+' · '+source['url'])
        sections.append('[S'+str(n)+']\n'+'\n'.join(lines))
    sections.append('[S4]\nQuestions documentaires :\n'+'\n'.join(q['label'] for q in kb['questions']))
    sections.append('[S5]\nDomaines :\n'+'\n'.join(x['label']+' — '+x['fact']+' '+x['limit'] for x in kb['domains']))
    sections.append('[S6]\nSources publiques :\n'+'\n'.join(x['publisher']+' — '+x['title']+' — '+x['url'] for x in kb['sources'].values()))
    sections.append('[S7]\nRègles ENTSI : priorité sécurité, contradictions, profils non exclusifs, inconnues distinctes des absences ; identifier les journaux et rapports déjà disponibles. Aucune connexion OT, cause certaine, autorisation ou transmission.')
    return dict(document_id=DOC,version_number=version,title='Ascenseur — profils et dossier spécialiste (formation)',allowed_roles=['R-A'],text='\n\n'.join(sections),synthetic_only=True)

def seed_publication(info,tokens):
    v=info.create(tokens['AUTHOR-A'],publication_body())
    for rev,(action,role) in enumerate((('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A'))):
        v=info.action(tokens[role],v['version_id'],action,{'expected_revision':rev,'reason':'Revue simulée de la synthèse publique de formation ; aucune autorisation'})
    return v

from packages.application.technical_memory_diff import TechnicalMemory as PreviousMemory

class TechnicalMemory(PreviousMemory):
    def binding(self,c,b,actor,s):
        active=[v for v in self.info.rows(c,DOC) if v['status']=='PUBLISHED']
        if len(active)!=1:return None
        v=active[0]
        # Only the packaged, reviewed structured model is executable. A free-form
        # replacement in the information catalog is never compiled into rules.
        if s['asset_id']!='DEMO-A' or s['context']['scope']!='A':return None
        if v['version_number']!=2 or not set(v['allowed_roles']).intersection(actor.roles) or v['text']!=publication_body()['text']:return None
        return dict(incident_revision=s['revision'],context_digest=canonical_digest(s['context']),asset_id=s['asset_id'],actor_id=actor.actor_id,entitlement_revision=actor.entitlement_revision,corpus_digest=b.engine.digest,publication_id=v['version_id'],publication_revision=v['revision'],publication_digest=v['source_sha256'],knowledge_sha256=knowledge()[1])
    def evaluate(self,token,iid,body,save=False):
        with self.db.transaction() as c:
            b,a,s=self.access(c,token,iid,'CHECK')
            if not isinstance(body,dict) or type(body.get('revision')) is not int:reject(422,'INVALID_TECHNICAL_INPUT')
            if body['revision']!=s['revision']:reject(409,'STALE_REVISION')
            if s['state'] not in ('OPEN','QUALIFYING'):reject(409,'TECHNICAL_REVIEW_NOT_AVAILABLE')
            binding=self.binding(c,b,a,s)
            if binding is None:reject(409,'TECHNICAL_KNOWLEDGE_NOT_PUBLISHED')
            rows=self.records(c,iid);head=rows[-1]['digest'] if rows else None
            expected={'revision','family','observations'}|({'binding','expected_head','reason'} if save else set())
            if set(body)!=expected:reject(422,'INVALID_TECHNICAL_INPUT')
            r=reason({k:body[k] for k in ('revision','family','observations')})
            r.update(incident_id=iid,asset_id=s['asset_id'],context=s['context'],actor_id=a.actor_id,entitlement_revision=a.entitlement_revision,binding=binding,head=head)
            if not save:return r
            if body['binding']!=binding or body['expected_head']!=head:reject(409,'STALE_TECHNICAL_REVIEW')
            why=body['reason']
            if type(why) is not str or not 0<len(why.strip())<=500 or not r['observations']:reject(422,'INVALID_TECHNICAL_SAVE')
            if len(rows)>=LIMIT:reject(409,'TECHNICAL_MEMORY_CAPACITY')
            r['draft_only']=False;r['recorded_report_only']=True
            event=dict(seq=len(rows)+1,incident_id=iid,binding=binding,roles=list(a.roles),previous_digest=head,recorded_at=self.service.clock(),reason=why.strip(),assessment=r)
            h=canonical_digest(event);self.q(c,'INSERT INTO technical_assessments VALUES (?,?,?,?)',iid,event['seq'],dump(event),h)
            return dict(event,digest=h,current=True)
