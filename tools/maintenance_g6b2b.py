"""Training-only incident paths executed through the real G5e4 service and ASGI API.
No industrial actions, no automatic conversion of public information into evidence.
"""
from pathlib import Path
import json, uuid, time
from fastapi.testclient import TestClient
from packages.contracts.validation import canonical_digest
from tools.demo_g4b import demo
ROOT=Path(__file__).resolve().parents[1]
def design():
    return json.loads((ROOT/'maintenance_lab/scenarios.json').read_text(encoding='utf-8'))

def seed(service,app,tokens):
    d=design(); t=tokens['AGENT-A']
    before=service.knowledge.manifest
    with service.db.transaction() as c: fingerprint=canonical_digest(before(c))
    source=d['source']
    body={'document_id':'INFO-AUDIT-MAINT','version_number':1,'title':'Audit public NYCT — retour d’expérience maintenance','allowed_roles':['R-A'],'text':'[S1]\n'+source['facts']+'\n\n[S2]\n'+source['publisher']+' — '+source['date']+'\n'+source['url']+'\n'+source['boundary'],'synthetic_only':True}
    v=app.state.information.create(tokens['AUTHOR-A'],body)
    for rev,(action,role) in enumerate((('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A'))):
        v=app.state.information.action(tokens[role],v['version_id'],action,{'expected_revision':rev,'reason':'Copie informative de formation, sans autorité opérationnelle'})
    for x in d['cases']:
        service.create(t,'CREATE-'+x['id'],{'incident_id':x['id'],'report':x['report']});service.grant(x['id'],'AGENT-A','EXPORT')
    service.create(t,'CREATE-LAB-PAST',{'incident_id':'LAB-PAST','report':'EXERCICE FICTIF ANTÉRIEUR. Dossier de suivi de formation ; aucune réparation réelle.'})
    with TestClient(app) as c:
        p=PathRunner(c,t,'LAB-PAST');p.qualify();p.obs('C1');p.check();p.guide();p.outcome();assert p.read()['state']=='RESOLVED_VERIFIED'
    service.grant('LAB-PAST','AGENT-A','EXPORT')
    with service.db.transaction() as c: assert canonical_digest(before(c))==fingerprint
    # No governance or extra agent credentials in the training session.
    for actor in tokens:
        if actor!='AGENT-A':service.revoke(actor)
    return t

class PathRunner:
    def __init__(self,client,token,iid): self.c=client;self.token=token;self.iid=iid;self.rev=0;self.trace=[]
    def call(self,path,body=None,status=200):
        start=time.perf_counter();headers={'Authorization':'Bearer '+self.token,'Idempotency-Key':uuid.uuid4().hex}
        r=self.c.get(path,headers=headers) if body is None else self.c.post(path,json=body,headers=headers)
        self.trace.append({'path':path,'status':r.status_code,'elapsed_ms':round((time.perf_counter()-start)*1000,3)})
        if r.status_code!=status:raise AssertionError((path,r.status_code,r.text[:700]))
        return r.json()
    def read(self):return self.call('/incidents/'+self.iid)
    def cmd(self,action,status=200,**kw):
        r=self.call('/incidents/'+self.iid+'/'+action,{'expected_revision':self.rev,**kw},status)
        if status==200:self.rev=r['revision']
        return r
    def ctx(self,asset='DEMO-A',scope='A'):return self.cmd('context',asset_id=asset,scope=scope,mode='NORMAL')
    def qualify(self):self.cmd('begin');self.ctx()
    def obs(self,code,value=True):
        tag=uuid.uuid4().hex;self.cmd('evidence',code=code,value=value,evidence_id='P-'+tag);self.cmd('confirmations',proposal_id='P-'+tag,evidence_id='E-'+tag,event_id='C-'+tag,reason='Observation humaine de formation')
    def evaluate(self,issue):
        d=self.call('/incidents/'+self.iid+'/evaluate',{'expected_revision':self.rev});assert d['issue']==issue,d
        self.trace[-1].update(issue=d['issue'],revision=d['revision'],decision_id=d.get('decision_id'),reason_codes=d['reason_codes'],next_check_id=d.get('next_check_id'),procedure=d.get('applicable_procedure_version'))
        return d
    def check(self,value=True):
        d=self.evaluate('NEED_EVIDENCE');assert d['next_check_id']=='CHK-01';tag=uuid.uuid4().hex
        self.cmd('checks/CHK-01/confirm',decision_id=d['decision_id'],code='C2',value=value,evidence_id='E-'+tag,event_id='C-'+tag);return d
    def guide(self):
        d=self.evaluate('APPLICABLE');self.decision=d['decision_id'];args={'decision_id':self.decision};self.cmd('accept',**args);self.cmd('guidance-start',**args);self.cmd('steps/DEMO-STEP-01/confirm',**args);self.cmd('verification-request',**args);return d
    def outcome(self):
        tag=uuid.uuid4().hex;self.cmd('outcome-confirm',decision_id=self.decision,code='V1',value=True,evidence_id='E-'+tag,event_id='C-'+tag);return self.cmd('outcomes',decision_id=self.decision)

def run(dsn=None):
    from apps.api.pcm_6b2b import create_pcm_app
    results=[]
    with demo(dsn) as (s,tokens):
        app=create_pcm_app(s);t=seed(s,app,tokens)
        with TestClient(app) as c:
            p=PathRunner(c,t,'LAB-01');p.qualify();p.evaluate('ESCALATE');p.obs('C1');p.check();p.guide();assert p.cmd('outcomes',409,decision_id=p.decision)['code']=='OUTCOME_NOT_VERIFIED';p.outcome();assert p.read()['state']=='RESOLVED_VERIFIED';results.append({'case':'LAB-01','checks':['missing_context_evidence_abstains','next_check','guide','unproven_closure_refused','verified_training_outcome'],'trace':p.trace})
            p=PathRunner(c,t,'LAB-02');p.qualify();p.obs('C1');p.check();old=p.evaluate('APPLICABLE');p.ctx('DEMO-B','B');p.evaluate('ESCALATE');p.ctx();p.evaluate('ESCALATE');assert p.cmd('accept',409,decision_id=old['decision_id'])['code']=='STALE_DECISION';p.obs('C1');p.check();new=p.evaluate('APPLICABLE');assert old['decision_id']!=new['decision_id'];results.append({'case':'LAB-02','checks':['aba_rejects_old_decision','fresh_evidence_required','new_decision'],'trace':p.trace})
            p=PathRunner(c,t,'LAB-03');assert p.call('/incidents/LAB-PAST')['state']=='RESOLVED_VERIFIED';p.qualify();p.evaluate('ESCALATE');assert not p.call('/workspace/incidents/LAB-03/evidence')['evidence'];p.obs('C1');p.check();p.guide();assert p.cmd('outcomes',409,decision_id=p.decision)['code']=='OUTCOME_NOT_VERIFIED';p.cmd('close-unverified',reason='Preuve actuelle indisponible dans l’exercice');assert p.read()['state']=='CLOSED_UNVERIFIED';results.append({'case':'LAB-03','checks':['historical_outcome_not_reused','no_prior_evidence','unproven_closure_refused','closed_unverified'],'trace':p.trace})
    return {'status':'PASS_TRAINING_PATHS','backend':'postgres-test' if dsn else 'sqlite-test','training_only':True,'real_industrial_resolution':False,'reserved_runs':0,'cases':results,'checks_passed':sum(len(r['checks']) for r in results)}
