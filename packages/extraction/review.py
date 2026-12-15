"""Human review: opaque, process-local tickets; no model write authority."""
import secrets,time,threading,copy
from packages.application.service import reject,fields,identifier,token_digest,REF
from packages.contracts.validation import canonical_digest
from packages.domain.incident import Actor,stamp
from packages.extraction.service import extract,snapshot

class Review:
    def __init__(self,service,llm=None,ttl=300):
        self.s=service;self.llm=llm;self.ttl=ttl;self.tickets={};self.lock=threading.Lock()
    def preview(self,token,iid,rev):
        before=snapshot(self.s,token,iid,rev)[3];d=extract(self.s,token,iid,rev,self.llm)
        if snapshot(self.s,token,iid,rev)[3]!=before:reject(409,'STALE_EXTRACTION')
        if not d['proposals']:return {**d,'review_ticket':None}
        ticket=secrets.token_urlsafe(32)
        with self.lock:
            now=time.monotonic();self.tickets={k:v for k,v in self.tickets.items() if v[0]>now}
            if len(self.tickets)>=64:reject(503,'REVIEW_CAPACITY')
            self.tickets[ticket]=(now+self.ttl,token_digest(token),before,copy.deepcopy(d))
        return {**d,'review_ticket':ticket,'review_expires_in_seconds':self.ttl}
    def commit(self,token,iid,key,body):
        fields(body,('expected_revision','review_ticket','choices'));identifier(iid);identifier(key)
        rev=body['expected_revision'];ticket=body['review_ticket'];choices=body['choices']
        if type(rev) is not int or rev<0 or type(ticket) is not str or len(ticket)>128 or type(choices) is not list or not 1<=len(choices)<=8:reject(422,'INVALID_REVIEW')
        for ch in choices:
            fields(ch,('index','action','reason'),('value',))
            if type(ch['index']) is not int or ch['action'] not in ('CONFIRM','REJECT','CORRECT') or type(ch['reason']) is not str or not 0<len(ch['reason'].strip())<=500:reject(422,'INVALID_REVIEW')
            if ch['action']=='CORRECT':
                if 'value' not in ch or (ch['value'] is not None and type(ch['value']) is not bool):reject(422,'INVALID_REVIEW')
            elif 'value' in ch:reject(422,'INVALID_REVIEW')
        fp=canonical_digest(['ai-review',iid,token_digest(token),body])
        # Read ticket without holding lock over DB work. The transactional revision prevents double consumption.
        with self.lock: entry=self.tickets.get(ticket)
        with self.s.db.transaction() as c:
            b=self.s.bound(c);a,g=b.actor(c,token,'CHECK');i=b.load(c,iid,a);s=i.snapshot()
            replay=b.replay(c,a,key,fp)
            if replay:return replay
            if not entry or entry[0]<=time.monotonic() or entry[1]!=token_digest(token):reject(409,'STALE_REVIEW')
            _,_,binding,d=entry; corpus=b.engine.corpus;at=self.s.clock()
            if d['incident_id']!=iid or d['revision']!=rev or s['revision']!=rev or s['state']!='QUALIFYING':reject(409,'STALE_REVIEW')
            allowed=set()
            for p in corpus['procedures']:
                if p['status']=='PUBLISHED' and s['asset_id'] in p['asset_ids'] and s['context']['scope'] in p['allowed_scope'] and set(a.roles).intersection(p['allowed_roles']) and stamp(p['valid_from'])<=stamp(at) and (not p['valid_to'] or stamp(at)<stamp(p['valid_to'])):allowed.update(x['code'] for x in p['predicates'])
            allowed&={'C1','C2','C3'}
            meta={'incident_id':iid,'revision':rev,'context_ref':s['context']['context_ref'],'asset_id':s['asset_id'],'corpus_version':corpus['corpus_version'],'corpus_digest':canonical_digest(corpus),'entitlement_revision':a.entitlement_revision,'report_digest':canonical_digest(s['report'])}
            if canonical_digest([meta,a.actor_id,sorted(a.roles),sorted(g),sorted(allowed)])!=binding:reject(409,'STALE_REVIEW')
            items=d['proposals']
            if sorted(ch['index'] for ch in choices)!=list(range(len(items))):reject(422,'REVIEW_ALL_CANDIDATES')
            if any(ch['action']=='CORRECT' and ch['value'] is items[ch['index']]['value'] for ch in choices):reject(422,'CORRECTION_MUST_CHANGE_VALUE')
            if any(p['code'] not in allowed or s['report']['text'][p['start']:p['end']]!=p['quote'] for p in items):reject(409,'STALE_REVIEW')
            b.engine.current();results=[]
            def uid(prefix):return prefix+'-'+secrets.token_hex(16)
            def apply(method,actor,**kwargs):
                old=i.snapshot()['revision'];getattr(i,method)(old,actor,at,**kwargs);return b.persist(c,i,a.actor_id,old)
            def propose(actor,eid,code,value,**extra):return apply('add_proposal',actor,evidence_id=eid,code=code,value=value,source_ref=REF,observed_at=at,**extra)
            ai=Actor('LOCAL-LLM',a.roles,a.entitlement_revision,False,False)
            for ch in sorted(choices,key=lambda x:x['index']):
                p=items[ch['index']];parent=uid('R');ex=uid('X');confirmed=None
                # The parent is an unconfirmed report reference, not a human assertion of model polarity.
                propose(a,parent,p['code'],None)
                model_ref='review:'+canonical_digest([meta,p,d['model_status'],d['model']])
                propose(ai,ex,p['code'],p['value'],assertion_type='EXTRACTED',parent_id=parent,model_ref=model_ref)
                target=ex
                if ch['action']!='CONFIRM':apply('reject_proposal',a,proposal_id=ex,reason=ch['reason'])
                if ch['action']=='CORRECT':
                    target=uid('R');propose(a,target,p['code'],ch['value'])
                if ch['action']!='REJECT':
                    confirmed=uid('E');apply('confirm',a,proposal_id=target,evidence_id=confirmed,event_id=uid('C'),reason=ch['reason'])
                results.append({'index':ch['index'],'action':ch['action'],'parent_id':parent,'extracted_id':ex,'confirmed_id':confirmed,'model_ref':model_ref})
            audit=self.s.audit(c,{'action':'AI_HUMAN_REVIEW','actor_id':a.actor_id,'incident_id':iid,'binding':meta,'model_status':d['model_status'],'model':d['model'],'proposals':items,'choices':choices,'results':results})
            receipt=b.record_receipt(c,a,key,fp,{'incident_id':iid,'revision':i.snapshot()['revision'],'state':i.snapshot()['state'],'reviewed':results,'audit_digest':audit,'not_authorization':True})
        with self.lock:self.tickets.pop(ticket,None)
        return receipt
    def history(self,token,iid):
        import json
        identifier(iid)
        with self.s.db.transaction() as c:
            b=self.s.bound(c);a,_=b.actor(c,token,'READ');s=b.load(c,iid,a).snapshot();self.s.audit_head(c)
            rows=[]
            for raw,digest in self.s.q(c,'SELECT event_json,digest FROM workspace_audit ORDER BY sequence DESC').fetchall():
                e=json.loads(raw)
                if e.get('action')!='AI_HUMAN_REVIEW' or e.get('incident_id')!=iid:continue
                rows.append({'at':e['at'],'revision':e['binding']['revision'],'current_context':e['binding']['context_ref']==s['context']['context_ref'],'model_status':e['model_status'],'model_id':(e['model'] or {}).get('model_id'),'proposals':e['proposals'],'choices':e['choices'],'results':e['results'],'audit_digest':digest})
                if len(rows)==20:break
            return {'revision':s['revision'],'reviews':rows,'historical_only':True}
