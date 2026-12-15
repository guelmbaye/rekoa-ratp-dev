"""Synthetic workspace. Owner-only commands; explicit local grants, minimal shared summary.
All outputs are local. A transfer is an operator attestation, never delivery proof.
"""
from copy import deepcopy
from packages.application.knowledge import GovernedService, BoundService, BoundDB, SnapshotEngine
from packages.application.service import Service, reject, fields, identifier, dump
from packages.domain.incident import Registry, Actor, stamp
from packages.contracts.validation import canonical_digest, require
import json

class WorkspaceService(GovernedService):
    def q(self,c,s,*a): return self.db.sql(c,s,a)
    def migrate(self):
        self.knowledge.migrate()
        with self.db.transaction() as c:
            for stmt in (self.root/'migrations/003_workspace.sql').read_text(encoding='utf-8').split(';'):
                if stmt.strip(): self.q(c,stmt)
            self.audit_head(c)
    def audit_head(self,c):
        prev=None; n=0
        for seq,raw,h in self.q(c,'SELECT sequence,event_json,digest FROM workspace_audit ORDER BY sequence').fetchall():
            n+=1; e=json.loads(raw)
            if seq!=n or e.get('sequence')!=n or e.get('previous_digest')!=prev or canonical_digest(e)!=h: reject(503,'WORKSPACE_AUDIT_INTEGRITY')
            prev=h
        return n,prev
    def audit(self,c,event):
        n,prev=self.audit_head(c); e={**event,'sequence':n+1,'previous_digest':prev,'at':self.clock()}; h=canonical_digest(e)
        self.q(c,'INSERT INTO workspace_audit VALUES (?,?,?)',n+1,dump(e),h); return h
    def bound(self,c):
        b=BoundService(BoundDB(self.db,c),self.root,self.clock); b.engine=SnapshotEngine(self.root,self.knowledge.manifest(c)); b.registry=Registry(self.root,b.engine.corpus); return b
    def grant(self,iid,recipient,permission,active=True):
        """Trusted local administrator only; no HTTP route. Revision-bound, default deny."""
        identifier(iid); identifier(recipient); require(permission in ('SUMMARY','EXPORT') and type(active) is bool,'invalid permission')
        with self.db.transaction() as c:
            owner=self.q(c,'SELECT owner_id FROM incidents WHERE incident_id=?',iid).fetchone(); account=self.q(c,'SELECT revision,active,grants FROM accounts WHERE actor_id=?',recipient).fetchone()
            if not owner or not account: reject(404,'NOT_FOUND')
            if active and (not account[1] or 'READ' not in json.loads(account[2])): reject(403,'FORBIDDEN')
            if permission=='EXPORT' and recipient!=owner[0]: reject(403,'EXPORT_OWNER_ONLY')
            self.q(c,'INSERT INTO incident_access VALUES (?,?,?,?,?) ON CONFLICT(incident_id,actor_id,permission) DO UPDATE SET active=excluded.active,entitlement_revision=excluded.entitlement_revision',iid,recipient,permission,int(active),account[0]); self.audit(c,{'action':'LOCAL_ACCESS_GRANT' if active else 'LOCAL_ACCESS_REVOKE','incident_id':iid,'recipient':recipient,'permission':permission,'entitlement_revision':account[0]})
    def allowed(self,c,iid,actor,permission):
        return self.q(c,'SELECT active,entitlement_revision FROM incident_access WHERE incident_id=? AND actor_id=? AND permission=?',iid,actor.actor_id,permission).fetchone()==(1,actor.entitlement_revision)
    def access(self,c,b,token,iid,permission='SUMMARY'):
        actor,_=b.actor(c,token,'READ'); row=self.q(c,'SELECT owner_id FROM incidents WHERE incident_id=?',iid).fetchone()
        if not row: reject(404,'NOT_FOUND')
        owner=row[0]==actor.actor_id
        if not owner and (permission!='SUMMARY' or not self.allowed(c,iid,actor,'SUMMARY')): reject(404,'NOT_FOUND')
        if permission=='EXPORT' and not self.allowed(c,iid,actor,'EXPORT'): reject(403,'EXPORT_GRANT_REQUIRED')
        if owner: i=b.load(c,iid,actor)
        else:
            # Owner identity used only internally to verify storage, not for caller authority.
            i=b.load(c,iid,Actor(row[0],(),0,True))
        return actor,i,owner
    @staticmethod
    def summary(s,owner):
        result={k:s[k] for k in ('incident_id','revision','state','asset_id')}; result['access']='OWNER' if owner else 'SHARED_SUMMARY'; result['synthetic_only']=True; return result
    def list_incidents(self,token):
        with self.db.transaction() as c:
            b=self.bound(c); actor,_=b.actor(c,token,'READ'); rows=self.q(c,'SELECT incident_id FROM incidents WHERE owner_id=? OR incident_id IN (SELECT incident_id FROM incident_access WHERE actor_id=? AND permission=? AND active=1 AND entitlement_revision=?) ORDER BY incident_id LIMIT 100',actor.actor_id,actor.actor_id,'SUMMARY',actor.entitlement_revision).fetchall(); result=[]
            for (iid,) in rows:
                _,i,owner=self.access(c,b,token,iid); result.append(self.summary(i.snapshot(),owner))
            return {'incidents':result,'limit':100,'synthetic_only':True}
    def incident_summary(self,token,iid):
        with self.db.transaction() as c:
            b=self.bound(c); _,i,owner=self.access(c,b,token,iid); return self.summary(i.snapshot(),owner)
    def visible_sources(self,b,actor):
        at=stamp(self.clock()); roles=set(actor.roles); corpus=b.engine.corpus
        v={p['version_id'] for p in corpus['procedures'] if p['status']=='PUBLISHED' and roles.intersection(p['allowed_roles']) and stamp(p['valid_from'])<=at and (not p['valid_to'] or at<stamp(p['valid_to']))}
        v.update(m['source_ref']['version_id'] for m in corpus['degraded_modes'] if roles.intersection(m['allowed_roles']))
        # Report is owner-scoped, outcome criterion is revealed only through a current authorized procedure.
        v.add('DEMO-REPORT-v1'); return v
    def projection(self,b,actor,i):
        s=i.snapshot(); visible=self.visible_sources(b,actor); decisions=i._issued; rows=[]; redacted=0
        for e in s['evidence']:
            vid=e['source_ref']['version_id']; confirmation=next((v for v in s['confirmations'] if v['evidence_id']==e['evidence_id']),None)
            ok=vid in visible
            if vid=='DEMO-OUT01-v1' and confirmation:
                d=decisions.get(confirmation['decision_id']); ok=bool(d and d['applicable_procedure_version'] in visible and d['corpus_version']==b.engine.corpus['corpus_version'])
            if not ok or (e['value'] is not None and type(e['value']) is not bool) or e['code'] not in {'C1','C2','C3','V1'}: redacted+=1; continue
            p=s['provenance'][e['evidence_id']]; anchor=any(v['parent_id']==e['evidence_id'] and child['assertion_type']=='EXTRACTED' for child in s['evidence'] for v in [s['provenance'][child['evidence_id']]]); ref=e['source_ref']; require(b.registry.source(ref)==p['source_sha256'],'evidence source mismatch')
            # Do not disclose free text, model/actor identities or other evidence IDs via lineage.
            rows.append({'evidence_id':e['evidence_id'],'assertion_type':e['assertion_type'],'code':e['code'],'value':e['value'],'unit':e['unit'],'status':e['status'],'source_ref':ref,'source_sha256':p['source_sha256'],'recorded_at':e['recorded_at'],'observed_at':e['observed_at'],'context_current':e['context_ref']==s['context']['context_ref'],'provenance_only':anchor,'human_confirmation':bool(confirmation),'confirmation_at':confirmation['confirmed_at'] if confirmation else None})
        # Expose only references from the current authorized catalog, never a reusable decision.
        history=[]
        for d in decisions.values():
            if d['source_refs'] and all(r['version_id'] in visible for r in d['source_refs']):
                history.append({'revision':d['revision'],'issue':d['issue'],'source_refs':d['source_refs'],'corpus_version':d['corpus_version'],'reason_codes':d['reason_codes'],'historical_only':True})
        return {'incident':self.summary(s,True),'corpus_version':b.engine.corpus['corpus_version'],'evidence':rows,'redacted_evidence_count':redacted,'decision_history':sorted(history,key=lambda d:(d['revision'],d['issue'],d['corpus_version'])),'historical_only':True}
    def evidence_view(self,token,iid):
        with self.db.transaction() as c:
            b=self.bound(c); actor,i,owner=self.access(c,b,token,iid,'DETAIL'); return self.projection(b,actor,i)
    def export(self,token,iid,body):
        fields(body,('expected_revision',)); require(type(body['expected_revision']) is int and body['expected_revision']>=0,'invalid revision')
        with self.db.transaction() as c:
            b=self.bound(c); actor,i,owner=self.access(c,b,token,iid,'EXPORT'); s=i.snapshot()
            if body['expected_revision']!=s['revision']: reject(409,'STALE_REVISION')
            data=self.projection(b,actor,i); data.update(format='REKOA-DEMO-EXPORT-v1',synthetic_only=True,exported_at=self.clock(),not_an_authorization=True); digest=canonical_digest(data)
            audit=self.audit(c,{'action':'LOCAL_EXPORT','incident_id':iid,'actor_id':actor.actor_id,'revision':s['revision'],'entitlement_revision':actor.entitlement_revision,'export_digest':digest,'corpus_version':data['corpus_version']}); return {'data':data,'sha256':digest,'audit_digest':audit}
    def contacts(self,b,actor):
        rows=[]
        for d in b.engine.corpus['directory']:
            if d['role'] in actor.roles:
                h=b.registry.source(d['source_ref']); rows.append({**deepcopy(d),'source_sha256':h,'synthetic_only':True,'reachable':False})
        return rows
    def directory(self,token):
        with self.db.transaction() as c:
            b=self.bound(c); actor,_=b.actor(c,token,'READ'); return {'contacts':self.contacts(b,actor),'synthetic_only':True,'routing_validated':False}
    def prepared_dossier(self,b,actor,i,rev,target_role):
        at=self.clock(); s=i._start(rev,actor,at,True); e=s['events'][-1]
        if s['state']!='QUALIFYING' or e['event_type']!='ESCALATION_PREPARED': reject(409,'NO_CURRENT_PREPARATION')
        d=e['payload']['decision']; fresh=i.evaluate(actor,at)
        if e['actor_id']!=actor.actor_id or e['entitlement_revision']!=actor.entitlement_revision or d['corpus_version']!=b.engine.corpus['corpus_version'] or stamp(at)>=stamp(d['valid_until']) or fresh['issue']!=d['issue'] or fresh['reason_codes']!=d['reason_codes']: reject(409,'STALE_PREPARATION')
        contact=next((x for x in self.contacts(b,actor) if x['role']==target_role),None)
        if not contact: reject(403,'TARGET_NOT_AUTHORIZED')
        dossier={'incident_id':s['incident_id'],'revision':rev,'preparation_digest':e['digest'],'decision_id':d['decision_id'],'reason_codes':d['reason_codes'],'target_role':contact['role'],'directory_ref':contact['source_ref'],'directory_sha256':contact['source_sha256'],'synthetic_only':True,'transmitted':False}; return s,dossier,canonical_digest(dossier),at
    def preview_transfer(self,token,iid,body):
        fields(body,('expected_revision','target_role')); rev=body['expected_revision']; require(type(rev) is int and rev>=0,'invalid revision'); identifier(body['target_role'])
        with self.db.transaction() as c:
            b=self.bound(c); actor,_=b.actor(c,token,'CHECK'); i=b.load(c,iid,actor)
            if rev!=i.snapshot()['revision']: reject(409,'STALE_REVISION')
            _,dossier,h,_=self.prepared_dossier(b,actor,i,rev,body['target_role']); return {'dossier':dossier,'dossier_digest':h,'status':'PREPARED','delivery_verified':False}
    def transfer(self,token,iid,key,body):
        fields(body,('expected_revision','target_role','dossier_digest','attested')); rev=body['expected_revision']; require(type(rev) is int and rev>=0 and body['attested'] is True,'explicit attestation required'); identifier(body['target_role']); identifier(body['dossier_digest']); fp=canonical_digest(['synthetic-transfer',iid,body])
        with self.db.transaction() as c:
            b=self.bound(c); actor,_=b.actor(c,token,'CHECK'); i=b.load(c,iid,actor); receipt=b.replay(c,actor,key,fp)
            if receipt: return receipt
            if rev!=i.snapshot()['revision']: reject(409,'STALE_REVISION')
            s,dossier,h,at=self.prepared_dossier(b,actor,i,rev,body['target_role'])
            if body['dossier_digest']!=h: reject(409,'DOSSIER_DIGEST_MISMATCH')
            s['state']='ESCALATED'; i._record(s,'ESCALATION_TRANSFER_ATTESTED',actor,at,{'dossier':dossier,'dossier_digest':h,'operator_attested':True,'delivery_verified':False,'synthetic_only':True}); receipt=b.persist(c,i,actor.actor_id,rev); receipt.update(transfer_status='DEMO_MANUAL_ATTESTATION',dossier_digest=h,delivery_verified=False,synthetic_only=True); self.audit(c,{'action':'DEMO_TRANSFER_ATTESTED','incident_id':iid,'actor_id':actor.actor_id,'revision':receipt['revision'],'dossier_digest':h}); return b.record_receipt(c,actor,key,fp,receipt)
