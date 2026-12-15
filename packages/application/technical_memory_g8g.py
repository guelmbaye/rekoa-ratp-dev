"""G8g: equipment-specific report memory, separate published knowledge and role scopes."""
from packages.application.service import reject, dump
from packages.contracts.validation import canonical_digest
from packages.application.technical_memory_g8e import TechnicalMemory as ElevatorMemory, LIMIT
from tools.industrial_knowledge_g8e import reason as elevator_reason
from tools.industrial_knowledge_g8g import knowledge, reason as escalator_reason
DOC='INFO-KB-ESCALATOR-REPORT'

def publication_body():
    kb,h=knowledge()
    sections=['[S1]\nFormation fictive ENTSI, pas une procédure. SHA-256 : '+h,
              '[S2]\n'+ '\n'.join(q['label'] for q in kb['questions']),
              '[S3]\n'+'\n'.join(p['label']+' — '+p['limit']+' — '+kb['sources'][p['source']]['publisher']+' — '+p['section'] for p in kb['patterns']),
              '[S4]\n'+'\n'.join(x['publisher']+' — '+x['title']+' — '+x['url'] for x in kb['sources'].values())]
    return dict(document_id=DOC,version_number=1,title='Escalator — signalements documentaires (formation)',allowed_roles=['R-B'],text='\n\n'.join(sections),synthetic_only=True)

def seed_publication(info,t):
    v=info.create(t['AUTHOR-B'],publication_body())
    for rev,(action,role) in enumerate((('submit','AUTHOR-B'),('approve','APPROVER-B'),('publish','PUBLISHER-B'))):
        v=info.action(t[role],v['version_id'],action,{'expected_revision':rev,'reason':'Publication fictive de formation, sans autorité'})
    return v

class TechnicalMemory(ElevatorMemory):
    def binding(self,c,b,actor,s):
        if s['asset_id']=='DEMO-A' and s['context']['scope']=='A' and s['incident_id']!='LAB-ESC-01':
            return super().binding(c,b,actor,s)
        if s['asset_id']!='DEMO-B' or s['context']['scope']!='B' or 'R-B' not in actor.roles:return None
        # DEMO-B is only assigned to escalators in this synthetic exercise.
        if s['incident_id']!='LAB-ESC-01':return None
        active=[v for v in self.info.rows(c,DOC) if v['status']=='PUBLISHED']
        if len(active)!=1:return None
        v=active[0]
        if v['version_number']!=1 or v['allowed_roles']!=['R-B'] or v['text']!=publication_body()['text']:return None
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
            family='ESCALATOR' if binding['publication_id']==DOC+'-v1' else 'ELEVATOR'
            if body['family']!=family:reject(422,'TECHNICAL_FAMILY_CONTEXT_MISMATCH')
            r=(escalator_reason if family=='ESCALATOR' else elevator_reason)({k:body[k] for k in ('revision','family','observations')})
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
