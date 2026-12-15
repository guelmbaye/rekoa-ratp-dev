"""Real loopback HTTP; no LLM required for read-only information governance."""
import socket,threading,time
import httpx,uvicorn
from tools.demo_g4b import demo
from apps.api.pcm_5e3 import create_pcm_app
from packages.contracts.validation import canonical_digest
from hashlib import sha256

BODY={'document_id':'INFO-INVENTAIRE','version_number':1,'title':'Inventaire documentaire de formation','allowed_roles':['R-A'],'text':'[S1]\nLa fiche fictive comporte un identifiant de classement.\n\n[S2]\nLe registre fictif contient les références de formation.\n','synthetic_only':True}
def run(dsn=None):
    checks=[]
    with demo(dsn) as (s,t):
        t['OTHER']=s.provision('OTHER',['R-B'],['READ'])
        with s.db.transaction() as c:before=canonical_digest(s.knowledge.manifest(c))
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(create_pcm_app(s),log_level='error',access_log=False));thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            assert server.started
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=15) as c:
                def call(path,body=None,who='AGENT-A',status=200):
                    h={'Authorization':'Bearer '+t[who]} if who else {};r=c.get(path,headers=h) if body is None else c.post(path,json=body,headers=h);assert r.status_code==status,(path,r.status_code);assert r.headers['cache-control']=='no-store';return r.json()
                def action(vid,a,rev,who,status=200):return call('/information/governance/'+vid+'/'+a,{'expected_revision':rev,'reason':'Revue documentaire fictive'},who,status)
                def search(q,who='AGENT-A'):return call('/information/search?q='+q,who=who)
                call('/information/import',BODY,None,401);call('/information/import',BODY,'AGENT-A',403);checks.append('authenticated_author_only')
                call('/information/import',{**BODY,'allowed_roles':['R-B']},'AUTHOR-A',422);call('/information/import',{**BODY,'procedure_id':'DEMO-P01'},'AUTHOR-A',422);checks.append('bounded_information_contract')
                v=call('/information/import',BODY,'AUTHOR-A',201);vid=v['version_id'];assert v['status']=='DRAFT' and search('fiche')['hits']==[];checks.append('draft_hidden')
                action(vid,'publish',0,'PUBLISHER-A',409);action(vid,'submit',0,'AUTHOR-A');action(vid,'approve',1,'APPROVER-A');p=action(vid,'publish',2,'PUBLISHER-A');assert p['status']=='PUBLISHED';checks.append('independent_publication')
                hits=search('fiche')['hits'];assert len(hits)==1;h=hits[0];assert h['exact_excerpt']==BODY['text'][h['start_char']:h['end_char']] and h['source_sha256']==sha256(BODY['text'].encode()).hexdigest() and h['not_authorization'];assert search('fiche','OTHER')['hits']==[];checks.append('authorized_exact_citation')
                assert search('INFO-UNKNOWN')['hits']==[];checks.append('unknown_exact_reference_abstains')
                r=call('/information/governance/'+vid+'/history',who='PUBLISHER-A');assert [e['action'] for e in r['events']]==['IMPORT','SUBMIT','APPROVE','PUBLISH'];call('/information/governance/'+vid+'/history',status=403);checks.append('attributed_restricted_history')
                b={**BODY,'version_number':2,'text':'[S1]\nLa nouvelle fiche fictive porte un identifiant de formation.'};n=call('/information/import',b,'AUTHOR-A',201)['version_id'];action(n,'submit',0,'AUTHOR-A');action(n,'approve',1,'APPROVER-A');action(n,'publish',2,'PUBLISHER-A');assert search(vid)['hits']==[] and {h['source_ref']['version_id'] for h in search('fiche')['hits']}=={n};checks.append('atomic_replacement')
                action(n,'withdraw',3,'PUBLISHER-A');assert search('fiche')['hits']==[];call('/information/documents/'+n,status=404);checks.append('withdrawal_immediate')
                with s.db.transaction() as con:assert canonical_digest(s.knowledge.manifest(con))==before,'OPERATIONAL_MANIFEST_CHANGED'
                assert call('/ai/retrieval?q=INFO-INVENTAIRE-v2')['hits']==[],'INFORMATION_REFERENCE_MATCHED_OPERATIONAL';checks.append('operational_corpus_unchanged')
                for q in ('INFO-INVENTAIRE-v1','INFO-ABSENT-v2','INFO-INVENTAIRE-v2 CHK-01'):
                    result=call('/ai/retrieval?q='+q);assert result['hits']==[] and result['ranking_backend']=='INFORMATION_NAMESPACE_EXCLUDED','INFORMATION_NAMESPACE_BOUNDARY'
                assert call('/ai/retrieval?q=CHK-01')['hits'][0]['source_ref']['section']=='S2','OPERATIONAL_REFERENCE_REGRESSION'
                result=call('/ai/retrieval?q=symbolique');assert result['hits'] and result['ranking_backend']==('POSTGRES_FTS' if dsn else 'PYTHON_REFERENCE'),'OPERATIONAL_FTS_REGRESSION';checks.append('namespace_boundary_and_operational_reference')
        finally:server.should_exit=True;thread.join(15);sock.close()
    return {'status':'PASS_HTTP_G5E3','checks_passed':len(checks),'checks':checks,'backend':'postgres-test' if dsn else 'sqlite-test','synthetic_only':True,'no_model_required':True}
