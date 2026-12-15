"""G5e3 additive informational API; original operational routes unchanged."""
from fastapi import Header,Body
from time import perf_counter
from packages.retrieval.ranking import tokens
from packages.retrieval.service import snapshot
from packages.retrieval.hybrid_pg import retrieve_pg
from packages.retrieval.hybrid import THRESHOLD
from apps.api.pcm_5e1 import create_pcm_app as previous
from packages.application.information import Information
from packages.application.service import reject

def operational_retrieval(service,token,query,iid=None,revision=None,*,embedder=None):
    # INFO- references belong exclusively to the informational catalog. Never
    # split them into FTS terms or send them to the semantic model, even in a
    # mixed query. Other queries retain the unchanged G5b2 retrieval path.
    if type(query) is not str or not 0<len(query.strip())<=200 or not any(c.isalnum() for c in query):reject(422,'INVALID_QUERY')
    if (iid is None)!=(revision is None) or (iid is not None and (type(revision) is not int or revision<0 or not iid or len(iid)>128)):reject(422,'INVALID_CONTEXT')
    if not any(t.startswith('info-') for t in tokens(query)):
        return retrieve_pg(service,token,query,iid,revision,embedder=embedder)
    start=perf_counter()
    meta,_,binding=snapshot(service,token,iid,revision)
    _,_,current=snapshot(service,token,iid,revision)
    if current!=binding:reject(409,'STALE_RETRIEVAL')
    return {**meta,'status':'ABSTAIN','abstention_reason':'NO_MATCH_IN_AUTHORIZED_CORPUS','retrieval_mode':'LEXICAL_ONLY','semantic_status':'EXACT_REFERENCE_LEXICAL','model':None,'semantic_threshold':THRESHOLD,'ranker':'INFO_NAMESPACE_BOUNDARY_G5E3','ranking_backend':'INFORMATION_NAMESPACE_EXCLUDED','hits':[],'latency_ms':round((perf_counter()-start)*1000,2),'exploratory_only':True,'not_authorization':True,'synthetic_only':True}

def create_pcm_app(service,embedder=None,llm=None):
    app=previous(service,embedder,llm);app.title='REKOA G5e3 — DEMO';app.version='0.6.7'
    info=Information(service);info.migrate();app.state.information=info
    def token(auth):
        if not auth or not auth.startswith('Bearer '):reject(401,'UNAUTHENTICATED')
        return auth[7:]
    # Replace only the G5e3 operational retrieval route; upstream files stay frozen.
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None)!='/ai/retrieval']
    @app.get('/ai/retrieval')
    def retrieval(q:str,iid:str|None=None,revision:int|None=None,authorization:str|None=Header(None)):
        return operational_retrieval(service,token(authorization),q,iid,revision,embedder=embedder)
    @app.post('/information/import',status_code=201)
    def intake(body:dict=Body(...),authorization:str|None=Header(None)):
        return info.create(token(authorization),body)
    @app.get('/information/governance')
    def review(authorization:str|None=Header(None)):
        return {'versions':info.visible(token(authorization),governance=True),'synthetic_only':True}
    @app.post('/information/governance/{vid}/{action}')
    def action(vid:str,action:str,body:dict=Body(...),authorization:str|None=Header(None)):
        return info.action(token(authorization),vid,action,body)
    @app.get('/information/search')
    def search(q:str,authorization:str|None=Header(None)):
        return info.search(token(authorization),q)
    @app.get('/information/documents/{vid}')
    def document(vid:str,authorization:str|None=Header(None)):
        return info.visible(token(authorization),vid=vid)[0]
    @app.get('/information/governance/{vid}/history')
    def history(vid:str,authorization:str|None=Header(None)):
        return info.history(token(authorization),vid)
    return app
