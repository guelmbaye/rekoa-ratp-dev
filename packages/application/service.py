"""Server-only command boundary, synthetic documentary scope. No caller actor, snapshot,
policy, event clock, or arbitrary method dispatch. Sessions and grants checked in the
same transaction as each command. All database writers must use this boundary.
"""
import hashlib, json, secrets, re
from datetime import datetime, timezone, timedelta
from packages.contracts.validation import canonical_digest, ContractError, require, validate
from packages.domain.decision import DecisionEngine, ControlledIncident
from packages.domain.incident import Registry, Actor, verify_event_chain, stamp

GRANTS={'READ','CHECK','GUIDE'}
REF={'document_id':'DEMO-REPORT','version_id':'DEMO-REPORT-v1','section':'S1'}
# action -> required grant, mandatory fields, optional fields, specific domain method
ACTIONS={
 'begin':('CHECK',(),(), 'begin'),
 'context':('CHECK',('asset_id','mode','scope'),(), 'set_context'),
 'evidence':('CHECK',('evidence_id','code','value'),(), 'add_proposal'),
 'confirmations':('CHECK',('proposal_id','evidence_id','event_id','reason'),('supersedes_id',), 'confirm'),
 'reject-proposal':('CHECK',('proposal_id','reason'),(), 'reject_proposal'),
 'withdraw-confirmation':('CHECK',('evidence_id','reason'),(), 'withdraw_confirmation'),
 'check-confirm':('CHECK',('decision_id','code','value','evidence_id','event_id','check_id'),(), 'confirm_check'),
 'accept':('GUIDE',('decision_id',),(), 'accept'),
 'guidance-start':('GUIDE',('decision_id',),(), 'begin_guidance'),
 'step-confirm':('GUIDE',('decision_id','step_id'),(), 'confirm_step'),
 'verification-request':('GUIDE',('decision_id',),(), 'request_verification'),
 'outcome-confirm':('GUIDE',('decision_id','code','value','evidence_id','event_id'),(), 'confirm_outcome'),
 'outcomes':('GUIDE',('decision_id',),(), 'verify_outcome'),
 'close-unverified':('GUIDE',('reason',),(), 'close_unverified'),
 'reset-guidance':('GUIDE',('reason',),(), 'reset_guidance'),
 'escalations':('CHECK',('decision_id',),(), 'prepare_escalation'),
}
class Rejection(Exception):
    def __init__(self,status,code): self.status=status; self.code=code; super().__init__(code)
def reject(status,code): raise Rejection(status,code)
def now(): return datetime.now(timezone.utc).isoformat()
def dump(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def token_digest(t): return hashlib.sha256(t.encode('utf-8')).hexdigest()
def fields(body,mandatory,optional=()):
    if type(body) is not dict or not set(mandatory)<=set(body)<=set(mandatory)|set(optional): reject(422,'INVALID_INPUT')
    try:
        if len(dump(body))>16384: reject(422,'INVALID_INPUT')
    except (TypeError,ValueError): reject(422,'INVALID_INPUT')
def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}',value): reject(422,'INVALID_INPUT')
    return value
class Service:
    def __init__(self,db,root,clock=now):
        self.db=db; self.engine=DecisionEngine(root); self.registry=Registry(root,self.engine.corpus); self.clock=clock
    def q(self,c,s,*a): return self.db.sql(c,s,a)
    def provision(self,actor_id,roles,grants,ttl_hours=8):
        """Local administrator only (no API). Reprovisioning revokes old sessions."""
        identifier(actor_id); roles=sorted(set(roles)); grants=sorted(set(grants)); require(set(grants)<=GRANTS and 'READ' in grants,'invalid grants'); require(set(roles)<=set(self.engine.corpus['roles']),'invalid roles'); require(0<ttl_hours<=24,'invalid TTL')
        token=secrets.token_urlsafe(32)
        with self.db.transaction() as c:
            row=self.q(c,'SELECT revision FROM accounts WHERE actor_id=?',actor_id).fetchone(); rev=row[0]+1 if row else 1
            self.q(c,'INSERT INTO accounts(actor_id,roles,grants,revision,active) VALUES (?,?,?,?,1) ON CONFLICT(actor_id) DO UPDATE SET roles=excluded.roles, grants=excluded.grants, revision=excluded.revision, active=1',actor_id,dump(roles),dump(grants),rev)
            self.q(c,'UPDATE sessions SET revoked=1 WHERE actor_id=?',actor_id)
            self.q(c,'INSERT INTO sessions(token_hash,actor_id,expires_at,revision) VALUES (?,?,?,?)',token_digest(token),actor_id,(stamp(self.clock())+timedelta(hours=ttl_hours)).isoformat(),rev)
        return token
    def revoke(self,actor_id):
        with self.db.transaction() as c:
            self.q(c,'UPDATE accounts SET revision=revision+1,active=0 WHERE actor_id=?',actor_id); self.q(c,'UPDATE sessions SET revoked=1 WHERE actor_id=?',actor_id)
    def actor(self,c,token,grant):
        if not isinstance(token,str) or len(token)>256 or not token: reject(401,'UNAUTHENTICATED')
        r=self.q(c,'SELECT a.actor_id,a.roles,a.grants,a.revision,a.active,s.expires_at,s.revision,s.revoked FROM sessions s JOIN accounts a ON a.actor_id=s.actor_id WHERE s.token_hash=?',token_digest(token)).fetchone()
        if not r or not r[4] or r[7] or r[3]!=r[6] or stamp(self.clock())>=stamp(r[5]): reject(401,'UNAUTHENTICATED')
        grants=set(json.loads(r[2])); roles=tuple(json.loads(r[1]));
        if 'READ' not in grants or grant not in grants: reject(403,'FORBIDDEN')
        return Actor(r[0],roles,r[3],True,grant in ('CHECK','GUIDE')),grants
    def load(self,c,iid,actor):
        r=self.q(c,'SELECT revision,snapshot,digest FROM incidents WHERE incident_id=? AND owner_id=?',iid,actor.actor_id).fetchone()
        if not r: reject(404,'NOT_FOUND')
        s=json.loads(r[1]); hist=self.q(c,'SELECT snapshot,digest FROM incident_revisions WHERE incident_id=? AND revision=?',iid,r[0]).fetchone(); audit=self.q(c,'SELECT revision,event_json,digest FROM audit_events WHERE incident_id=? ORDER BY revision',iid).fetchall()
        if not (s['incident_id']==iid and s['revision']==r[0] and canonical_digest(s)==r[2] and hist and json.loads(hist[0])==s and hist[1]==r[2] and verify_event_chain(s) and len(audit)==len(s['events']) and all(n==e['revision'] and json.loads(raw)==e and h==e['digest'] for (n,raw,h),e in zip(audit,s['events']))): reject(503,'STORAGE_INTEGRITY')
        i=ControlledIncident.__new__(ControlledIncident); i._registry=self.registry; i.engine=self.engine; i._state=s; i._issued={}
        for did,raw,h in self.q(c,'SELECT decision_id,decision_json,digest FROM decisions WHERE incident_id=? AND actor_id=?',iid,actor.actor_id).fetchall():
            d=json.loads(raw); validate('Decision',d)
            if canonical_digest(d)!=h or d['decision_id']!=did or d['incident_id']!=iid: reject(503,'STORAGE_INTEGRITY')
            i._issued[did]=d
        return i
    def persist(self,c,i,owner,previous=None):
        s=i.snapshot(); iid=s['incident_id']; rev=s['revision']; raw=dump(s); h=canonical_digest(s)
        require(verify_event_chain(s),'invalid event chain')
        if previous is None:
            self.q(c,'INSERT INTO incidents VALUES (?,?,?,?,?)',iid,owner,rev,raw,h)
        else:
            require(rev==previous+1,'invalid revision advance'); cur=self.q(c,'UPDATE incidents SET revision=?,snapshot=?,digest=? WHERE incident_id=? AND revision=?',rev,raw,h,iid,previous); require(cur.rowcount==1,'STALE_REVISION')
        self.q(c,'INSERT INTO incident_revisions VALUES (?,?,?,?)',iid,rev,raw,h)
        event=s['events'][-1]; self.q(c,'INSERT INTO audit_events VALUES (?,?,?,?)',iid,rev,dump(event),event['digest'])
        return {'incident_id':iid,'revision':rev,'state':s['state']}
    def replay(self,c,actor,key,fingerprint):
        identifier(key); r=self.q(c,'SELECT fingerprint,receipt FROM idempotency_keys WHERE actor_id=? AND key_id=?',actor.actor_id,key).fetchone()
        if r:
            if r[0]!=fingerprint: reject(409,'IDEMPOTENCY_CONFLICT')
            return {**json.loads(r[1]),'replayed':True}
    def record_receipt(self,c,actor,key,fp,receipt):
        self.q(c,'INSERT INTO idempotency_keys VALUES (?,?,?,?)',actor.actor_id,key,fp,dump(receipt)); return {**receipt,'replayed':False}
    def create(self,token,key,body):
        fields(body,('incident_id','report')); iid=identifier(body['incident_id']); require(isinstance(body['report'],str) and 0<len(body['report'].strip())<=4000,'invalid report'); fp=canonical_digest(['create',body])
        with self.db.transaction() as c:
            actor,_=self.actor(c,token,'CHECK'); receipt=self.replay(c,actor,key,fp)
            if receipt: return receipt
            if self.q(c,'SELECT 1 FROM incidents WHERE incident_id=?',iid).fetchone(): reject(409,'IDENTIFIER_UNAVAILABLE')
            self.engine.current(); i=ControlledIncident(self.registry,self.engine,iid,body['report'],actor,self.clock()); return self.record_receipt(c,actor,key,fp,self.persist(c,i,actor.actor_id))
    def read(self,token,iid):
        with self.db.transaction() as c:
            actor,_=self.actor(c,token,'READ'); i=self.load(c,iid,actor); s=i.snapshot()
            # Historical status only: no persisted decision or procedure text exposed by GET.
            return {k:s[k] for k in ('incident_id','revision','state','report','asset_id','context')}
    def evaluate(self,token,iid,body):
        fields(body,('expected_revision',)); rev=body['expected_revision']; require(type(rev) is int and rev>=0,'invalid revision')
        with self.db.transaction() as c:
            actor,grants=self.actor(c,token,'CHECK'); i=self.load(c,iid,actor)
            if rev!=i.snapshot()['revision']: reject(409,'STALE_REVISION')
            d=i.evaluate(actor,self.clock());
            # Without GUIDE, do not disclose an applicable procedure or issue a usable GUIDE decision.
            if d['issue']=='APPLICABLE' and 'GUIDE' not in grants: return {'issue':'ESCALATE','reason_codes':['GUIDE_GRANT_REQUIRED'],'revision':rev}
            self.q(c,'INSERT INTO decisions VALUES (?,?,?,?,?,?) ON CONFLICT(incident_id,decision_id) DO NOTHING',iid,d['decision_id'],rev,actor.actor_id,dump(d),canonical_digest(d)); return d
    def command(self,token,iid,action,key,body):
        if action not in ACTIONS: reject(404,'NOT_FOUND')
        grant,mandatory,optional,method=ACTIONS[action]; fields(body,('expected_revision',*mandatory),optional); rev=body['expected_revision']; require(type(rev) is int and rev>=0,'invalid revision'); fp=canonical_digest([iid,action,body]); args={k:v for k,v in body.items() if k!='expected_revision'}
        for k,v in args.items():
            if k not in ('value','reason','supersedes_id'): identifier(v)
            if k=='value': require(v is None or type(v) is bool,'invalid value')
            if k=='reason': require(type(v) is str and 0<len(v.strip())<=1000,'invalid reason')
            if k=='supersedes_id' and v is not None: identifier(v)
        with self.db.transaction() as c:
            actor,grants=self.actor(c,token,grant); i=self.load(c,iid,actor); receipt=self.replay(c,actor,key,fp)
            if receipt: return receipt # historical receipt, not authorization or current state
            if rev!=i.snapshot()['revision']: reject(409,'STALE_REVISION')
            self.engine.current(); at=self.clock()
            if action=='evidence': args.update(source_ref=REF,observed_at=at)
            if action=='context':
                require(args['mode'] in ('NORMAL','DEGRADED','UNKNOWN') and args['scope'] in ('A','B','UNKNOWN'),'invalid context')
            if action=='check-confirm':
                check=args.pop('check_id'); d=i._issued.get(args['decision_id']);
                if not d or d['next_check_id']!=check: reject(409,'STALE_DECISION')
            if action in ('guidance-start','step-confirm','verification-request','outcome-confirm','outcomes'):
                if i.snapshot().get('guidance',{}).get('decision',{}).get('decision_id')!=args.pop('decision_id'): reject(409,'STALE_DECISION')
            result=getattr(i,method)(rev,actor,at,**args)
            receipt=self.persist(c,i,actor.actor_id,rev)
            if action=='escalations': receipt['escalation']=result
            return self.record_receipt(c,actor,key,fp,receipt)
