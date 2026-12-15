"""Governed informational assessment snapshots. No G2 evidence or authority.
Uses existing document lifecycle and shared DB transaction mutex. Hash chain detects
accidental corruption, not malicious privileged database administrators.
"""
import json
from packages.application.service import reject, dump
from packages.contracts.validation import canonical_digest
from tools.differentiation_g6b2f import knowledge, reason

DOC='INFO-KB-ELEVATOR-DIFF'
LIMIT=100

def publication_body(version=1):
    kb,h=knowledge()
    sections=['[S1]\nFiche de formation : différenciation des signalements, pas une procédure. SHA-256 du modèle : '+h]
    for n,p in enumerate(kb['patterns'],2):
        source=kb['sources'][p['source']]
        criteria=' ; '.join(next(q['label'] for q in kb['questions'] if q['id']==k)+' : '+('mentionné' if v=='PRESENT' else 'explicitement absent') for k,v in p['requires'].items())
        sections.append(f"[S{n}]\n{p['label']}\nCritères documentaires : {criteria}\nLimite : {p['limit']}\nSource : {source['publisher']} — {source['title']} — {p['section']} — {source['url']}")
    sections.append('[S6]\nQuestions documentaires :\n'+'\n'.join(q['label'] for q in kb['questions']))
    sections.append('[S7]\nRègles de tri proposées par ENTSI : priorité aux mentions de danger, d’arrêt inattendu ou de nivellement ; traiter les contradictions ; collecter uniquement les informations déjà disponibles ; distinguer les profils de porte à partir des mentions d’obstacle et d’alignement. Les inconnues ne sont pas des absences. Aucun contrôle physique, aucune autorisation, aucune cause certaine.')
    sections.append('[S8]\nDomaines généraux :\n'+'\n'.join(x['label']+' — '+x['fact']+' '+x['limit']+' Source : '+kb['sources'][x['source']]['url'] for x in kb['domains']))
    return dict(document_id=DOC,version_number=version,title='Ascenseur — différenciation des signalements (formation)',allowed_roles=['R-A'],text='\n\n'.join(sections),synthetic_only=True)

def seed_publication(info,tokens):
    v=info.create(tokens['AUTHOR-A'],publication_body())
    for rev,(action,role) in enumerate((('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A'))):
        v=info.action(tokens[role],v['version_id'],action,{'expected_revision':rev,'reason':'Revue simulée de la synthèse publique de formation ; aucune autorisation'})
    return v

class TechnicalMemory:
    def __init__(self,service,info):self.service=service;self.db=service.db;self.info=info
    def q(self,c,s,*args):return self.db.sql(c,s,args)
    def migrate(self):
        with self.db.transaction() as c:
            self.q(c,'''CREATE TABLE IF NOT EXISTS technical_assessments (incident_id TEXT NOT NULL, seq INTEGER NOT NULL, snapshot TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY (incident_id,seq), FOREIGN KEY (incident_id) REFERENCES incidents(incident_id))''')
    def binding(self,c,b,actor,s):
        active=[v for v in self.info.rows(c,DOC) if v['status']=='PUBLISHED']
        if len(active)!=1:return None
        v=active[0]
        # Only the packaged, reviewed structured model is executable. A free-form
        # replacement in the information catalog is never compiled into rules.
        if not set(v['allowed_roles']).intersection(actor.roles) or v['text']!=publication_body()['text']:return None
        return dict(incident_revision=s['revision'],context_digest=canonical_digest(s['context']),asset_id=s['asset_id'],actor_id=actor.actor_id,entitlement_revision=actor.entitlement_revision,corpus_digest=b.engine.digest,publication_id=v['version_id'],publication_revision=v['revision'],publication_digest=v['source_sha256'],knowledge_sha256=knowledge()[1])
    def records(self,c,iid):
        rows=self.q(c,'SELECT seq,snapshot,digest FROM technical_assessments WHERE incident_id=? ORDER BY seq',iid).fetchall();result=[];prev=None
        try:
            for n,(seq,raw,h) in enumerate(rows,1):
                r=json.loads(raw)
                if seq!=n or r['seq']!=seq or r['incident_id']!=iid or r['previous_digest']!=prev or canonical_digest(r)!=h:raise ValueError('chain')
                result.append(dict(r,digest=h));prev=h
        except (ValueError,KeyError,TypeError):reject(503,'TECHNICAL_MEMORY_INTEGRITY')
        return result
    def access(self,c,token,iid,grant):
        b=self.service.bound(c);actor,_=b.actor(c,token,grant);s=b.load(c,iid,actor).snapshot();b.engine.current();return b,actor,s
    def view(self,token,iid,revision):
        with self.db.transaction() as c:
            b,a,s=self.access(c,token,iid,'READ')
            if revision!=s['revision']:reject(409,'STALE_REVISION')
            binding=self.binding(c,b,a,s);rows=self.records(c,iid)
            # Old contents remain attributed historical reports, not current findings.
            # Restrict full content to actor and still-valid entitlement revision.
            visible=[r for r in rows if r['binding']['actor_id']==a.actor_id and r['binding']['entitlement_revision']==a.entitlement_revision and set(r['roles']).intersection(a.roles)]
            return dict(incident_id=iid,revision=revision,binding=binding,head=rows[-1]['digest'] if rows else None,records=[dict(r,current=bool(binding and r['binding']==binding and r is rows[-1] and s['state'] in ('OPEN','QUALIFYING'))) for r in visible],not_authorization=True)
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
