"""Verify real CPU inference separately from synthetic regression; HOLD unless all required runs pass."""
import argparse,hashlib,json,os,sys,math,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify
from tools.verify_gate3a import execute
from tools.verify_gate4a import COUNTS,MODULES
from tools.verify_gate5a import upstream as earlier,EXPECTED
from tools.http_g5b1 import run as http_run

def upstream():
    f=ROOT/'evidence/upstream';m=json.loads((f/'gate5a_manifest.json').read_text());p=f/'gate5a_report.json';r=json.loads(p.read_text());prov=json.loads((f/'gate5a_provenance.json').read_text());assert prov['report_sha256']==hashlib.sha256(p.read_bytes()).hexdigest() and prov['kind']=='OPERATOR_REPORTED_NOT_RERUN';assert r['status']=='PASS_GATE5A' and r['package']['registered_files']==162 and not r['errors'] and len(m['files'])==162
    assert all(r['browser'][k]['checks_passed']==26 and r['http'][k]['checks_passed']==9 and not r['browser'][k]['external_requests'] and not r['browser'][k]['js_errors'] for k in ('sqlite','postgres'))
    assert all(t['exit_code']==0 and t['executed']==r['test_counts'][k] and len(t['outcomes'])==t['executed'] and all(x['status']=='ok' for x in t['outcomes']) for k,t in r['tests'].items())
    assert all(hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in m['files']);return {'status':'PASS_UPSTREAM_REPORTED_EVIDENCE','provenance':'OPERATOR_REPORTED_NOT_RERUN','gate5a':'PASS_GATE5A','unchanged_files':162,'earlier':earlier()}

def model_probe(directory,threads):
    from packages.retrieval.local_embedding import LocalEmbedding,DIMENSION
    import importlib.metadata as md
    start=time.perf_counter();e=LocalEmbedding(directory,threads);load=round((time.perf_counter()-start)*1000,2);start=time.perf_counter()
    v=e.encode(['Aucun geste physique.','No physical action.','La banane est un fruit tropical.','Aucun geste physique.']);elapsed=round((time.perf_counter()-start)*1000,2)
    assert len(v)==4 and all(len(x)==DIMENSION and all(math.isfinite(y) for y in x) and abs(sum(y*y for y in x)-1)<.001 for x in v)
    cos=lambda a,b:sum(x*y for x,y in zip(a,b));positive=cos(v[0],v[1]);negative=cos(v[0],v[2]);repeat=cos(v[0],v[3]);assert repeat>.999 and positive>negative, (positive,negative,repeat)
    return e,{'status':'PASS_REAL_LOCAL_EMBEDDINGS','identity':e.identity,'dimension':DIMENSION,'device':'cpu','load_ms':load,'batch_inference_ms':elapsed,'positive_cosine':positive,'negative_cosine':negative,'repeat_cosine':repeat,'runtime_versions':{n:md.version(n) for n in ('torch','transformers','huggingface-hub','safetensors')},'scope':'TECHNICAL_SMOKE_NOT_INDEPENDENT_QUALITY_BENCHMARK'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--postgres',action='store_true');p.add_argument('--http-only',action='store_true');p.add_argument('--browser');p.add_argument('--model-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--out',default='evidence/local/gate5b1.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local');out.parent.mkdir(parents=True,exist_ok=True)
    errors=[];tests={};http={};browser={};proof={};model={'status':'NOT_RUN'};embedder=None;pkg=verify(ROOT,ROOT/'manifest.json');dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if pkg['errors']:errors.append('Package integrity')
    if a.postgres and not dsn:errors.append('Missing dedicated PostgreSQL test DSN')
    if not errors:
        try:proof=upstream()
        except Exception as e:errors.append('Upstream evidence invalid: '+type(e).__name__)
        if a.model_dir:
            try:embedder,model=model_probe(a.model_dir,a.threads)
            except Exception as e:model={'status':'FAIL_REAL_LOCAL_EMBEDDINGS','error_type':type(e).__name__};errors.append('Model probe failed; inspect provisioning and dependencies')
        suites=[(k,'tests.unit.'+module,n,False) for (k,n),module in zip(COUNTS.items(),MODULES)]+[('gate5a_sqlite','tests.unit.test_retrieval',33,False),('gate5b1_sqlite','tests.unit.test_hybrid',21,False)]
        if dsn:suites.extend([('gate5a_postgres','tests.unit.test_retrieval',33,True),('gate5b1_postgres','tests.unit.test_hybrid',21,True)])
        for key,module,n,pg in suites:
            t=execute(module,postgres=pg);tests[key]=t
            if t['exit_code'] or t['executed']!=n or len(t['outcomes'])!=n or any(x['status']!='ok' for x in t['outcomes']):errors.append(key+' failed')
        expected=EXPECTED|{'exact_citation_and_read_only','real_model_cross_language_retrieval' if embedder else 'lexical_fallback_without_model'}
        for label,connection in [('sqlite',None)]+([('postgres',dsn)] if dsn else []):
            try:
                r=http_run(connection,embedder);http[label]=r
                if r['status']!='PASS_HTTP_G5B1' or r['checks_passed']!=10:errors.append('HTTP '+label)
            except Exception as e:errors.append('HTTP '+label+' '+type(e).__name__)
            if not a.http_only:
                try:
                    from tools.browser_g5b1 import run
                    r=run(out.parent/('browser-g5b1-'+label),a.browser,connection,embedder);browser[label]=r
                    if r['status']!='PASS_BROWSER_G5B1' or set(r['checks'])!=expected or r['checks_passed']!=27 or r['external_requests'] or r['js_errors']:errors.append('Browser '+label)
                except Exception as e:browser[label]={'status':'FAIL_OR_BLOCKED_BROWSER','error':str(e)[:1500]}
    if verify(ROOT,ROOT/'manifest.json')['errors']:errors.append('Final integrity')
    success=bool(embedder and model['status']=='PASS_REAL_LOCAL_EMBEDDINGS' and all(browser.get(k,{}).get('status')=='PASS_BROWSER_G5B1' and http.get(k,{}).get('status')=='PASS_HTTP_G5B1' for k in ('sqlite','postgres')))
    status='FAIL_GATE5B1' if errors else 'PASS_GATE5B1' if success else 'HOLD_REAL_MODEL_BROWSER_POSTGRES_VALIDATION'
    r={'release':'0.6.1','gate':'5b1','status':status,'full_gate_status':'HOLD_GATE5_FTS_PGVECTOR_LLM_INGESTION','timestamp_utc':datetime.now(timezone.utc).isoformat(),'package':pkg,'upstream':proof,'test_counts':{k:v['executed'] for k,v in tests.items()},'tests':tests,'http':http,'browser':browser,'semantic_model':model,'llm_status':'NOT_RUN','gate4_manual_ux':'HOLD','errors':errors,'synthetic_only':True,'deferred':['PostgreSQL FTS / pgvector and calibrated semantic retrieval','Generic signed ingestion and document review','Local isolated LLM, strict extraction and human confirmation','Model process isolation, inference timeout, dependency hashes and OS network isolation','Independent evaluation, offline release, manual UX review']}
    out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ('tests','upstream')},indent=2));return 1 if errors else 0 if success else 2
if __name__=='__main__':raise SystemExit(main())
