"""Native ASGI endpoint tests plus seed/isolation checks; no real network claims."""
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5e4 import create_pcm_app
from tools.seed_g5e4 import seed_information,BODY
from packages.contracts.validation import canonical_digest
from hashlib import sha256

def run(dsn=None):
    checks=[]
    with demo(dsn) as (s,t):
        app=create_pcm_app(s)
        with s.db.transaction() as c:before=canonical_digest(s.knowledge.manifest(c))
        v=seed_information(app.state.information,t);assert v['status']=='PUBLISHED' and v['revision']==3
        checks.append('seed_lifecycle')
        with TestClient(app) as c:
            def get(p,who='AGENT-A',status=200):
                r=c.get(p,headers={'Authorization':'Bearer '+t[who]} if who else {});assert r.status_code==status,(p,r.status_code);assert r.headers.get('cache-control')=='no-store';return r
            h=get('/').text;assert 'G5e4 / v0.6.8' in h and 'kb-information' in h and 'info-import' in h;assert '/pcm.js' in h;assert 'infoGovernance' in get('/pcm.js').text and 'knowledge-tabs' in get('/pcm.css').text;checks.append('release_assets')
            get('/information/search?q=INFO-REPERE-PCM-v1',None,401);get('/information/governance','AGENT-A',403);checks.append('authorization')
            r=get('/information/search?q=INFO-REPERE-PCM-v1').json();assert r['hits'] and r['not_authorization'] and not r['operational_corpus'];assert all(x['exact_excerpt']==BODY['text'][x['start_char']:x['end_char']] and x['source_sha256']==sha256(BODY['text'].encode()).hexdigest() for x in r['hits']);checks.append('seed_citations')
            assert get('/information/documents/'+v['version_id']).json()['text']==BODY['text'];checks.append('full_document')
            assert get('/ai/retrieval?q=INFO-REPERE-PCM-v1').json()['hits']==[];assert get('/ai/retrieval?q=CHK-01').json()['hits'];checks.append('namespace_boundary')
            r=get('/information/governance/'+v['version_id']+'/history','PUBLISHER-A').json();assert [e['actor_id'] for e in r['events']]==['AUTHOR-A','AUTHOR-A','APPROVER-A','PUBLISHER-A'];checks.append('attributed_history')
            with s.db.transaction() as con:assert canonical_digest(s.knowledge.manifest(con))==before
            checks.append('operational_unchanged')
    return dict(status='PASS_ASGI_G5E4',checks=checks,checks_passed=len(checks),backend='postgres-test' if dsn else 'sqlite-test',synthetic_only=True)
