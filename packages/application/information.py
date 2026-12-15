"""G5e3 bounded, synthetic informational TXT intake; NOT an operational corpus.
No path/URL input, no execution, no LLM input, no conversion into a procedure.
All writes share the application's transactional mutex. Audit hashes detect accidental
corruption; they are not signatures or protection against a privileged DB administrator.
"""
from hashlib import sha256
import json,re,unicodedata
from packages.application.service import Service, reject, fields, dump
from packages.contracts.validation import canonical_digest
from packages.retrieval.ranking import MARKER, segment, tokens, lexical_rank, fuse

DOC=re.compile(r'INFO-[A-Z0-9]{1,24}(?:-[A-Z0-9]{1,24}){0,3}')
REF=re.compile(r'info-[a-z0-9-]+')
GOV={'AUTHOR','APPROVE','PUBLISH'}
STATES={'DRAFT','IN_REVIEW','APPROVED','PUBLISHED','SUPERSEDED','WITHDRAWN'}
MAX_VERSIONS=64

def require_input(condition):
    if not condition: reject(422,'INVALID_INFORMATION_INPUT')

def blocks(s):
    raw=s['text']
    if sha256(raw.encode('utf-8')).hexdigest()!=s['source_sha256']:
        raise ValueError('SOURCE_HASH')
    return segment(dict(document_id=s['document_id'],version_id=s['version_id'],text=raw,sha256=s['source_sha256'],sections=s['sections']))

def validate_document(body,roles,known_roles):
    fields(body,('document_id','version_number','title','allowed_roles','text','synthetic_only'))
    d=body['document_id'];v=body['version_number'];title=body['title'];text=body['text'];scope=body['allowed_roles']
    require_input(type(d) is str and len(d)<=100 and DOC.fullmatch(d) and not re.search(r'-V\d+$',d))
    require_input(type(v) is int and 1<=v<=999 and body['synthetic_only'] is True)
    require_input(type(title) is str and 0<len(title.strip())<=120 and all(not unicodedata.category(c).startswith('C') for c in title))
    require_input(type(scope) is list and bool(scope) and len(scope)<=16 and all(type(x) is str for x in scope))
    require_input(len(scope)==len(set(scope)) and set(scope)<=set(known_roles) and set(scope)<=set(roles))
    require_input(type(text) is str and 0<len(text)<=12000 and len(text.encode('utf-8','surrogatepass'))<=16000)
    require_input(all(c in '\n\r\t' or not unicodedata.category(c).startswith('C') for c in text))
    marks=list(MARKER.finditer(text));require_input(1<=len(marks)<=8 and marks[0].start()==0)
    sections=[m.group(1) for m in marks];require_input(len(sections)==len(set(sections)) and all(re.fullmatch(r'S[1-9][0-9]?',x) for x in sections))
    s=dict(document_id=d,version_number=v,version_id=f'{d}-v{v}',title=title,allowed_roles=sorted(scope),text=text,source_sha256=sha256(text.encode('utf-8')).hexdigest(),sections=sections,synthetic_only=True,not_authorization=True,kind='INFORMATION_ONLY')
    try: blocks(s)
    except (ValueError,UnicodeError): reject(422,'INVALID_INFORMATION_SECTIONS')
    return s

class Information:
    def __init__(self,service): self.service=service;self.db=service.db;self.root=service.root;self.clock=service.clock
    def q(self,c,s,*args):return self.db.sql(c,s,args)
    def migrate(self):
        with self.db.transaction() as c:
            for stmt in (self.root/'migrations/004_information.sql').read_text(encoding='utf-8').split(';'):
                if stmt.strip():self.q(c,stmt)
    def actor(self,c,token,grant):return Service(self.db,self.root,self.clock).actor(c,token,grant)
    def load(self,c,row):
        vid,d,v,rev,raw,h=row
        try:
            s=json.loads(raw)
            if (s['version_id'],s['document_id'],s['version_number'],s['revision'])!=(vid,d,v,rev) or canonical_digest(s)!=h or s['status'] not in STATES:raise ValueError('snapshot')
            blocks(s)
            hist=self.q(c,'SELECT revision,snapshot,digest,event_json,event_digest FROM information_history WHERE version_id=? ORDER BY revision',vid).fetchall()
            if len(hist)!=rev+1:raise ValueError('history count')
            previous=None;content=None
            for idx,(r,sraw,sh,eraw,eh) in enumerate(hist):
                snap=json.loads(sraw);event=json.loads(eraw)
                invariant={k:val for k,val in snap.items() if k not in ('status','revision','approver','publisher')}
                if idx==0:content=invariant
                if invariant!=content or r!=idx or snap['revision']!=idx or canonical_digest(snap)!=sh or canonical_digest(event)!=eh or event['snapshot_digest']!=sh or event['previous_digest']!=previous or event['revision']!=idx or event['version_id']!=vid:raise ValueError('chain')
                previous=eh
            if hist[-1][2]!=h or json.loads(hist[-1][1])!=s:raise ValueError('head')
        except (ValueError,TypeError,KeyError,UnicodeError,IndexError):reject(503,'INFORMATION_INTEGRITY')
        return s
    def rows(self,c,doc=None):
        query='SELECT version_id,document_id,version_number,revision,snapshot,digest FROM information_versions'
        return [self.load(c,r) for r in (self.q(c,query+' WHERE document_id=? ORDER BY version_number',doc) if doc else self.q(c,query+' ORDER BY document_id,version_number')).fetchall()]
    def get(self,c,vid):
        row=self.q(c,'SELECT version_id,document_id,version_number,revision,snapshot,digest FROM information_versions WHERE version_id=?',vid).fetchone()
        if not row:reject(404,'NOT_FOUND')
        return self.load(c,row)
    def save(self,c,s,actor,action,reason,previous):
        vid=s['version_id'];rev=s['revision'];h=canonical_digest(s);old=self.q(c,'SELECT event_digest FROM information_history WHERE version_id=? AND revision=?',vid,rev-1).fetchone()
        event=dict(version_id=vid,revision=rev,actor_id=actor.actor_id,entitlement_revision=actor.entitlement_revision,action=action,reason=reason,at=self.clock(),snapshot_digest=h,previous_digest=old[0] if old else None)
        if previous is None:self.q(c,'INSERT INTO information_versions VALUES (?,?,?,?,?,?)',vid,s['document_id'],s['version_number'],rev,dump(s),h)
        else:
            if rev!=previous+1 or not old:reject(503,'INFORMATION_INTEGRITY')
            if self.q(c,'UPDATE information_versions SET revision=?,snapshot=?,digest=? WHERE version_id=? AND revision=?',rev,dump(s),h,vid,previous).rowcount!=1:reject(409,'STALE_INFORMATION_REVISION')
        self.q(c,'INSERT INTO information_history VALUES (?,?,?,?,?,?)',vid,rev,dump(s),h,dump(event),canonical_digest(event))
    def create(self,token,body):
        with self.db.transaction() as c:
            actor,_=self.actor(c,token,'AUTHOR')
            known=self.service.knowledge.manifest(c)['roles'];s=validate_document(body,actor.roles,known)
            if self.q(c,'SELECT COUNT(*) FROM information_versions').fetchone()[0]>=MAX_VERSIONS:reject(409,'INFORMATION_CAPACITY')
            prior=self.rows(c,s['document_id']);v=s['version_number']
            if v!=(prior[-1]['version_number']+1 if prior else 1) or (prior and prior[-1]['status'] not in ('PUBLISHED','WITHDRAWN')):reject(409,'INFORMATION_VERSION_CONFLICT')
            if prior and set(prior[-1]['allowed_roles'])!=set(s['allowed_roles']):reject(409,'INFORMATION_SCOPE_CHANGE_NOT_SUPPORTED')
            s.update(revision=0,status='DRAFT',author=actor.actor_id,approver=None,publisher=None,supersedes=prior[-1]['version_id'] if prior else None)
            self.save(c,s,actor,'IMPORT','Synthetic informational text',None)
            return s
    def action(self,token,vid,action,body):
        grant={'submit':'AUTHOR','approve':'APPROVE','publish':'PUBLISH','withdraw':'PUBLISH'}.get(action)
        if not grant:reject(404,'NOT_FOUND')
        fields(body,('expected_revision','reason'));rev=body['expected_revision'];reason=body['reason'];require_input(type(rev) is int and rev>=0 and type(reason) is str and 0<len(reason.strip())<=500)
        with self.db.transaction() as c:
            actor,_=self.actor(c,token,grant);s=self.get(c,vid)
            if not set(s['allowed_roles'])<=set(actor.roles):reject(404,'NOT_FOUND')
            if rev!=s['revision']:reject(409,'STALE_INFORMATION_REVISION')
            if action=='submit':
                if s['status']!='DRAFT' or s['author']!=actor.actor_id:reject(409,'INVALID_INFORMATION_LIFECYCLE_OR_DUTY')
                s['status']='IN_REVIEW'
            elif action=='approve':
                if s['status']!='IN_REVIEW' or s['author']==actor.actor_id:reject(409,'INVALID_INFORMATION_LIFECYCLE_OR_DUTY')
                s.update(status='APPROVED',approver=actor.actor_id)
            elif action=='publish':
                if s['status']!='APPROVED' or actor.actor_id in (s['author'],s['approver']):reject(409,'INVALID_INFORMATION_LIFECYCLE_OR_DUTY')
                others=self.rows(c,s['document_id']);active=[p for p in others if p['status']=='PUBLISHED']
                if len(active)>1 or (active and active[0]['version_id']!=s['supersedes']):reject(409,'INFORMATION_VERSION_CONFLICT')
                if active:
                    p=active[0];old=p['revision'];p.update(revision=old+1,status='SUPERSEDED');self.save(c,p,actor,'SUPERSEDE',reason,old)
                s.update(status='PUBLISHED',publisher=actor.actor_id)
            else:
                if s['status']!='PUBLISHED':reject(409,'INVALID_INFORMATION_LIFECYCLE_OR_DUTY')
                s['status']='WITHDRAWN'
            s['revision']+=1;self.save(c,s,actor,action.upper(),reason,rev);return s
    def visible(self,token,*,governance=False,vid=None):
        with self.db.transaction() as c:
            actor,grants=self.actor(c,token,'READ')
            if governance and not grants&GOV:reject(403,'FORBIDDEN')
            rows=self.rows(c);roles=set(actor.roles)
            rows=[s for s in rows if roles.intersection(s['allowed_roles']) and (governance or s['status']=='PUBLISHED') and (vid is None or s['version_id']==vid)]
            if vid is not None and not rows:reject(404,'NOT_FOUND')
            return rows
    def search(self,token,query):
        require_input(type(query) is str and 0<len(query.strip())<=200 and bool(tokens(query)))
        # Lexical ranking is small and bounded; keep authorization, integrity and ranking
        # within the same transaction. No model calls or external IO.
        with self.db.transaction() as c:
            actor,_=self.actor(c,token,'READ');roles=set(actor.roles)
            visible=[s for s in self.rows(c) if s['status']=='PUBLISHED' and roles.intersection(s['allowed_roles'])]
            passages=[b for s in visible for b in blocks(s)]
            exact={x for x in tokens(query) if REF.fullmatch(x)}
            if exact:passages=[b for b in passages if exact<={b['source_ref']['document_id'].lower(),b['source_ref']['version_id'].lower()}]
            hits=fuse(passages,lexical_rank(query,passages))
            titles={s['version_id']:s['title'] for s in visible}
            for h in hits:h.update(kind='INFORMATION_ONLY',title=titles[h['source_ref']['version_id']])
            return dict(status='RESULTS' if hits else 'ABSTAIN',hits=hits,not_authorization=True,synthetic_only=True,ranking_backend='INFORMATION_BM25',operational_corpus=False)
    def history(self,token,vid):
        with self.db.transaction() as c:
            actor,grants=self.actor(c,token,'READ')
            if not grants&GOV:reject(403,'FORBIDDEN')
            s=self.get(c,vid)
            if not set(actor.roles).intersection(s['allowed_roles']):reject(404,'NOT_FOUND')
            events=[{**json.loads(raw),'event_digest':h} for raw,h in self.q(c,'SELECT event_json,event_digest FROM information_history WHERE version_id=? ORDER BY revision',vid).fetchall()]
            return dict(version_id=vid,revision=s['revision'],events=events,not_authorization=True,synthetic_only=True)
