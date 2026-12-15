"""G3b1: governed, synthetic, prevalidated release catalog. No arbitrary procedure upload.
One database transaction owns the manifest and every operational command.
The original G3a Service remains a regression fixture, not the supported entrypoint.
"""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json, secrets
from datetime import timedelta
from packages.application.service import Service, GRANTS, ACTIONS, reject, fields, identifier, dump, token_digest, now
from packages.contracts.validation import canonical_digest, require, read_json, ContractError
from packages.contracts.corpus import validate_corpus
from packages.domain.decision import DecisionEngine, ControlledIncident
from packages.domain.incident import Registry, stamp

GOV={'AUTHOR','APPROVE','PUBLISH'}
CANDIDATE='DEMO-P01-v3'

def catalog(root):
    c=deepcopy(read_json(root/'corpus/demo/corpus.json'))
    p=deepcopy(next(p for p in c['procedures'] if p['version_id']=='DEMO-P01-v2'))
    path='corpus/demo/sources/DEMO-P01-v3.txt'; h=sha256((root/path).read_bytes()).hexdigest()
    # Digest pinned in source, not inferred as trusted merely because file exists.
    require(h==CANDIDATE_SHA,'candidate integrity mismatch')
    p.update(version_id=CANDIDATE,status='DRAFT',supersedes='DEMO-P01-v2',content_digest=h,check_ids=['CHK-03'])
    p['source_ref']['version_id']=CANDIDATE
    ch=deepcopy(next(ch for ch in c['checks'] if ch['check_id']=='CHK-01'))
    ch.update(check_id='CHK-03',procedure_version_id=CANDIDATE); ch['source_ref']['version_id']=CANDIDATE
    c['procedures'].append(p); c['checks'].append(ch); c['sources'].append(dict(document_id='DEMO-P01',version_id=CANDIDATE,path=path,sha256=h,sections=['S1','S2','S3']))
    return validate_corpus(root,c)

CANDIDATE_SHA='77d72e1b2acfc99877e2322ded89ca22c166e167822f68a32427e47de3d884d1'

class Knowledge:
    def __init__(self,db,root,clock=now): self.db=db; self.root=Path(root).resolve(); self.clock=clock
    def q(self,c,s,*a): return self.db.sql(c,s,a)
    def migrate(self):
        self.db.migrate()
        with self.db.transaction() as c:
            for stmt in (self.root/'migrations/002_knowledge.sql').read_text(encoding='utf-8').split(';'):
                if stmt.strip(): self.q(c,stmt)
            if not self.q(c,'SELECT 1 FROM knowledge_manifest WHERE id=1').fetchone():
                base=catalog(self.root); initial={'revision':0,'catalog_digest':canonical_digest(base),'versions':{p['version_id']:{'status':p['status'],'author':None,'approver':None} for p in base['procedures']}}
                self.save(c,initial,{'action':'BOOTSTRAP_SYNTHETIC','actor':'SYSTEM','at':self.clock()},None)
            self.load(c)
    def save(self,c,s,event,previous):
        h=canonical_digest(s); rev=s['revision']; prev=self.q(c,'SELECT event_digest FROM knowledge_history WHERE revision=?',rev-1).fetchone(); event={**event,'revision':rev,'manifest_digest':h,'previous_digest':prev[0] if prev else None}; eh=canonical_digest(event)
        if previous is None: self.q(c,'INSERT INTO knowledge_manifest VALUES (1,?,?,?)',rev,dump(s),h)
        else:
            require(rev==previous+1,'invalid knowledge revision'); cur=self.q(c,'UPDATE knowledge_manifest SET revision=?,snapshot=?,digest=? WHERE id=1 AND revision=?',rev,dump(s),h,previous); require(cur.rowcount==1,'STALE_REVISION')
        self.q(c,'INSERT INTO knowledge_history VALUES (?,?,?,?,?)',rev,dump(s),h,dump(event),eh)
    def load(self,c):
        row=self.q(c,'SELECT revision,snapshot,digest FROM knowledge_manifest WHERE id=1').fetchone()
        if not row: reject(503,'KNOWLEDGE_NOT_INITIALIZED')
        rev,raw,h=row; s=json.loads(raw)
        try: base=catalog(self.root)
        except (ContractError,OSError,ValueError): reject(503,'KNOWLEDGE_INTEGRITY')
        if canonical_digest(s)!=h or rev!=s['revision'] or s['catalog_digest']!=canonical_digest(base): reject(503,'KNOWLEDGE_INTEGRITY')
        history=self.q(c,'SELECT revision,snapshot,digest,event_json,event_digest FROM knowledge_history ORDER BY revision').fetchall(); prev=None
        if len(history)!=rev+1: reject(503,'KNOWLEDGE_INTEGRITY')
        for expected,(r,sraw,sh,eraw,eh) in enumerate(history):
            snapshot=json.loads(sraw); event=json.loads(eraw)
            if r!=expected or snapshot['revision']!=r or canonical_digest(snapshot)!=sh or canonical_digest(event)!=eh or event['previous_digest']!=prev or event['manifest_digest']!=sh or event['revision']!=r: reject(503,'KNOWLEDGE_INTEGRITY')
            prev=eh
        if history[-1][2]!=h or json.loads(history[-1][1])!=s: reject(503,'KNOWLEDGE_INTEGRITY')
        require(set(s['versions'])=={p['version_id'] for p in base['procedures']},'knowledge version set mismatch')
        return s,base
    def manifest(self,c):
        s,base=self.load(c); base['corpus_version']='DEMO-CORPUS-G3B-'+str(s['revision'])
        for p in base['procedures']: p['status']=s['versions'][p['version_id']]['status']
        return validate_corpus(self.root,base)
    def provision(self,actor_id,roles,grants,ttl_hours=8):
        identifier(actor_id); roles=sorted(set(roles)); grants=set(grants)
        require(grants<=GRANTS|GOV and 'READ' in grants,'invalid grants'); require(len(grants&GOV)<=1 and (not grants&GOV or not grants&{'CHECK','GUIDE'}),'governance duties must be separate'); require(set(roles)<=set(catalog(self.root)['roles']),'invalid roles'); require(0<ttl_hours<=24,'invalid TTL')
        token=secrets.token_urlsafe(32)
        with self.db.transaction() as c:
            row=self.q(c,'SELECT revision FROM accounts WHERE actor_id=?',actor_id).fetchone(); rev=row[0]+1 if row else 1
            self.q(c,'INSERT INTO accounts(actor_id,roles,grants,revision,active) VALUES (?,?,?,?,1) ON CONFLICT(actor_id) DO UPDATE SET roles=excluded.roles, grants=excluded.grants, revision=excluded.revision, active=1',actor_id,dump(roles),dump(sorted(grants)),rev)
            self.q(c,'UPDATE sessions SET revoked=1 WHERE actor_id=?',actor_id)
            self.q(c,'INSERT INTO sessions(token_hash,actor_id,expires_at,revision) VALUES (?,?,?,?)',token_digest(token),actor_id,(stamp(self.clock())+timedelta(hours=ttl_hours)).isoformat(),rev)
        return token
    def review(self,token,vid=None):
        with self.db.transaction() as c:
            actor,grants=Service(self.db,self.root,self.clock).actor(c,token,'READ')
            if not grants&GOV: reject(403,'FORBIDDEN')
            state,base=self.load(c)
            rows=[]
            for proc in base['procedures']:
                key=proc['version_id']
                if vid and key!=vid: continue
                if not set(actor.roles).intersection(proc['allowed_roles']): continue
                src=next(s for s in base['sources'] if s['version_id']==key)
                raw=(self.root/src['path']).read_bytes(); require(sha256(raw).hexdigest()==src['sha256'],'source changed')
                rows.append({'version_id':key,'lifecycle':state['versions'][key],'procedure':{**proc,'status':state['versions'][key]['status']},'checks':[ch for ch in base['checks'] if ch['procedure_version_id']==key],'sha256':src['sha256'],'text':raw.decode('utf-8')})
            if vid and not rows: reject(404,'NOT_FOUND')
            return {'revision':state['revision'],'versions':rows}
    def action(self,token,vid,action,body):
        grant={'submit':'AUTHOR','approve':'APPROVE','publish':'PUBLISH','withdraw':'PUBLISH'}.get(action)
        if not grant: reject(404,'NOT_FOUND')
        fields(body,('expected_revision','reason')); rev=body['expected_revision']; require(type(rev) is int and rev>=0,'invalid revision'); require(type(body['reason']) is str and 0<len(body['reason'].strip())<=1000,'invalid reason')
        with self.db.transaction() as c:
            auth=Service(self.db,self.root,self.clock); actor,grants=auth.actor(c,token,grant); s,base=self.load(c)
            if rev!=s['revision']: reject(409,'STALE_KNOWLEDGE_REVISION')
            if vid not in s['versions']: reject(404,'NOT_FOUND')
            v=s['versions'][vid]; proc=next(p for p in base['procedures'] if p['version_id']==vid)
            if not set(actor.roles).intersection(proc['allowed_roles']): reject(404,'NOT_FOUND')
            if action=='submit':
                if v['status']!='DRAFT': reject(409,'INVALID_LIFECYCLE')
                v.update(status='IN_REVIEW',author=actor.actor_id)
            elif action=='approve':
                if v['status']!='IN_REVIEW' or v['author']==actor.actor_id: reject(409,'INVALID_LIFECYCLE_OR_DUTY')
                v.update(status='APPROVED',approver=actor.actor_id)
            elif action=='publish':
                if v['status']!='APPROVED' or actor.actor_id in (v['author'],v['approver']): reject(409,'INVALID_LIFECYCLE_OR_DUTY')
                if not stamp(proc['valid_from'])<=stamp(self.clock()) or (proc['valid_to'] and stamp(self.clock())>=stamp(proc['valid_to'])): reject(409,'INVALID_VALIDITY_WINDOW')
                for other in base['procedures']:
                    if other['procedure_id']==proc['procedure_id'] and s['versions'][other['version_id']]['status']=='PUBLISHED': s['versions'][other['version_id']]['status']='SUPERSEDED'
                v['status']='PUBLISHED'
            else:
                if v['status']!='PUBLISHED': reject(409,'INVALID_LIFECYCLE')
                v['status']='WITHDRAWN'
            s['revision']+=1; self.save(c,s,{'action':action,'version_id':vid,'actor':actor.actor_id,'entitlement_revision':actor.entitlement_revision,'reason':body['reason'],'at':self.clock()},rev); self.manifest(c)
            return {'revision':s['revision'],'version_id':vid,'status':v['status']}

class BoundDB:
    """Request-local nested calls reuse the one already-locked connection."""
    def __init__(self,db,c): self.db=db; self.c=c; self.postgres=db.postgres
    def sql(self,c,sql,args=()): return self.db.sql(c,sql,args)
    @contextmanager
    def transaction(self): yield self.c

class SnapshotEngine(DecisionEngine):
    def __init__(self,root,corpus): self.root=root; self.corpus=deepcopy(corpus); self.digest=canonical_digest(corpus)
    def _load(self): return validate_corpus(self.root,deepcopy(self.corpus))

class GovernedIncident(ControlledIncident):
    def _input(self,actor):
        x=super()._input(actor); blocked={p['version_id'] for p in self.engine.corpus['procedures'] if p['status']!='PUBLISHED'}
        x['confirmed_observations']=[e for e in x['confirmed_observations'] if e['source_ref']['version_id'] not in blocked]
        return x
    def _completed(self,s):
        return tuple(e['payload']['check_id'] for e in s['events'] if e['event_type']=='CHECK_CONFIRMED' and e['payload']['context_ref']==s['context']['context_ref'] and e['payload']['decision']['corpus_version']==self.engine.corpus['corpus_version'])
    def _guide(self,expected,actor,at,state):
        s,d=super()._guide(expected,actor,at,state); require(d['corpus_version']==self.engine.corpus['corpus_version'],'STALE_GUIDANCE'); return s,d
    def confirm_step(self,expected,actor,at,step_id):
        s,d=self._guide(expected,actor,at,'IN_PROGRESS'); vid=d['applicable_procedure_version']
        if vid!=CANDIDATE: return super().confirm_step(expected,actor,at,step_id)
        require(step_id=='DEMO-STEP-03' and not s['guidance']['steps'],'unknown, unordered or repeated step'); ref={'document_id':'DEMO-P01','version_id':CANDIDATE,'section':'S3'}; self._registry.source(ref); s['guidance']['steps'].append(step_id); self._record(s,'STEP_CONFIRMED',actor,at,{'step_id':step_id,'source_ref':ref,'decision_id':d['decision_id']})
    def request_verification(self,expected,actor,at):
        s,d=self._guide(expected,actor,at,'IN_PROGRESS')
        if d['applicable_procedure_version']==CANDIDATE: require(s['guidance']['steps']==['DEMO-STEP-03'],'required step not confirmed')
        return super().request_verification(expected,actor,at)

class BoundService(Service):
    def read(self,token,iid):
        with self.db.transaction() as c:
            actor,grants=self.actor(c,token,'READ'); i=self.load(c,iid,actor); s=i.snapshot()
            result={k:s[k] for k in ('incident_id','revision','state','report','asset_id','context')}
            if s['state'] in ('PROCEDURE_APPLICABLE','IN_PROGRESS','PENDING_VERIFICATION'):
                result['guidance_status']='STALE_OR_NOT_AUTHORIZED'
                if 'GUIDE' in grants:
                    guide_actor,_=self.actor(c,token,'GUIDE')
                    try:
                        i._guide(s['revision'],guide_actor,self.clock(),s['state']); result['guidance_status']='CURRENT'
                    except ContractError: pass
            else: result['guidance_status']='NOT_ACTIVE'
            return result
    def load(self,c,iid,actor):
        i=super().load(c,iid,actor); i.__class__=GovernedIncident; return i

class GovernedService:
    def __init__(self,db,root,clock=now): self.db=db; self.root=Path(root).resolve(); self.clock=clock; self.knowledge=Knowledge(db,self.root,clock)
    def invoke(self,name,*args):
        with self.db.transaction() as c:
            b=BoundService(BoundDB(self.db,c),self.root,self.clock); b.engine=SnapshotEngine(self.root,self.knowledge.manifest(c)); b.registry=Registry(self.root,b.engine.corpus)
            return getattr(b,name)(*args)
    def create(self,*args): return self.invoke('create',*args)
    def read(self,*args): return self.invoke('read',*args)
    def evaluate(self,*args): return self.invoke('evaluate',*args)
    def command(self,*args): return self.invoke('command',*args)
    def provision(self,*args,**kwargs): return self.knowledge.provision(*args,**kwargs)
    def revoke(self,actor_id): return Service(self.db,self.root,self.clock).revoke(actor_id)
    def documents(self,token,query='',version_id=None):
        if type(query) is not str or len(query)>200: reject(422,'INVALID_INPUT')
        with self.db.transaction() as c:
            actor,_=Service(self.db,self.root,self.clock).actor(c,token,'READ'); corpus=self.knowledge.manifest(c); roles=set(actor.roles); visible={p['version_id'] for p in corpus['procedures'] if p['status']=='PUBLISHED' and roles.intersection(p['allowed_roles']) and stamp(p['valid_from'])<=stamp(self.clock()) and (p['valid_to'] is None or stamp(self.clock())<stamp(p['valid_to']))}
            visible.update(m['source_ref']['version_id'] for m in corpus['degraded_modes'] if roles.intersection(m['allowed_roles']))
            # Restrict to procedure and degraded-mode documents, not raw report/directory/criteria.
            rows=[]
            for s in corpus['sources']:
                if s['version_id'] not in visible or (version_id and s['version_id']!=version_id): continue
                raw=(self.root/s['path']).read_bytes(); require(sha256(raw).hexdigest()==s['sha256'],'source changed'); text=raw.decode('utf-8')
                if all(t.casefold() in (s['document_id']+' '+text).casefold() for t in query.split()): rows.append({'document_id':s['document_id'],'version_id':s['version_id'],'sections':s['sections'],'sha256':s['sha256'],'text':text})
            if version_id:
                if not rows: reject(404,'NOT_FOUND')
                return rows[0]
            return {'corpus_version':corpus['corpus_version'],'documents':rows}
