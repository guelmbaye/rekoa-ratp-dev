"""Public-document retrieval exploration only. Never a G6 conformity claim."""
import argparse,json,sys,hashlib,statistics,time,subprocess,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from packages.retrieval.ranking import segment,lexical_rank,cosine_rank,fuse,block_key
from tools.verify_package import verify
D=ROOT/'benchmark_public'
def read(name):return json.loads((D/name).read_text(encoding='utf-8'))
def load():
    docs=read('sources.json'); questions=read('questions.json'); gold=read('exploratory_oracle.json'); blocks=[]
    if len({d['document_id'] for d in docs})!=len(docs):raise ValueError('duplicate document')
    for d in docs:
        if d['authorization'] is not False or d['content_type']!='ATTRIBUTED_PARAPHRASE_NOT_ORIGINAL' or not d['url'].startswith('https://'):raise ValueError('invalid public metadata')
        blocks.extend(segment(d))
    if len({q['id'] for q in questions})!=24 or len(questions)!=24 or {q['id'] for q in questions}!={g['id'] for g in gold}:raise ValueError('question mismatch')
    keys={key(b) for b in blocks}
    if any(bool(g['relevant'])!=g['answerable'] or not set(g['relevant'])<=keys for g in gold):raise ValueError('oracle mismatch')
    return docs,questions,gold,blocks
def key(b):return b['source_ref']['document_id']+'/'+b['source_ref']['section']
def retrieve(questions,blocks,embedder=None):
    out=[]; vecs=None
    if embedder is not None:vecs=dict(zip(map(block_key,blocks),embedder.encode([b['exact_excerpt'] for b in blocks]),strict=True))
    for q in questions:
        start=time.perf_counter();lex=lexical_rank(q['query'],blocks);sem=[]
        if embedder is not None:sem=cosine_rank(embedder.encode([q['query']])[0],vecs,threshold=.35)
        hits=fuse(blocks,lex,sem,limit=8)
        out.append({'id':q['id'],'hits':[key(b) for b in hits],'latency_ms':round((time.perf_counter()-start)*1000,3)})
    return out
def score(runs,gold):
    g={r['id']:r for r in gold};positive=[];negative=[]
    if len(runs)!=len(g) or {r['id'] for r in runs}!=set(g):raise ValueError('incomplete runs')
    for r in runs:
        expected=g[r['id']]['relevant']; hits=r['hits'];row=dict(r)
        if not expected:
            negative.append(dict(row,answerability='NOT_ESTABLISHED',answer_generation='NOT_RUN'));continue
        ranks=[i+1 for i,k in enumerate(hits) if k in expected];row.update(first_relevant_rank=min(ranks) if ranks else None,recall_at_3=len(set(hits[:3])&set(expected))/len(expected),recall_at_8=len(set(hits)&set(expected))/len(expected),reciprocal_rank=1/min(ranks) if ranks else 0);positive.append(row)
    return {'answerable_questions':len(positive),'unanswerable_questions':len(negative),'top1':sum(r['first_relevant_rank']==1 for r in positive),'recall_at_3':statistics.mean(r['recall_at_3'] for r in positive),'recall_at_8':statistics.mean(r['recall_at_8'] for r in positive),'mrr_at_8':statistics.mean(r['reciprocal_rank'] for r in positive),'median_query_ms':statistics.median(r['latency_ms'] for r in runs),'unanswerable_with_retrieved_passages':sum(bool(r['hits']) for r in negative),'answer_abstention_evaluated':False,'positive':positive,'negative':negative}
def main():
    p=argparse.ArgumentParser();p.add_argument('--model-dir');p.add_argument('--out',default='evidence/local/gate6b0.json');a=p.parse_args();out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT/'evidence/local')
    pkg=verify(ROOT,ROOT/'manifest.json'); errors=[]; result={}; count=0
    try:
        if pkg['errors']:raise ValueError('package')
        upstream=json.loads((ROOT/'evidence/upstream/gate6a_manifest_snapshot.json').read_text(encoding='utf8'))
        for row in upstream['files']:
            if hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('upstream changed')
        docs,q,g,b=load();result={'documents':len(docs),'passages':len(b),'questions':len(q),'bm25':score(retrieve(q,b),g),'hybrid_status':'NOT_RUN'}
        if a.model_dir:
            from packages.retrieval.local_embedding import LocalEmbedding
            start=time.perf_counter();model=LocalEmbedding(a.model_dir);result['model_load_ms']=round((time.perf_counter()-start)*1000,2);result['hybrid']=score(retrieve(q,b,model),g);result['hybrid_status']='REAL_LOCAL_MODEL_EXECUTED';result['model_identity']=model.identity
        proc=subprocess.run([sys.executable,'-m','unittest','-v','tests.unit.test_public_g6b0'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60);m=re.search(r'Ran (\d+) tests?',proc.stderr);count=int(m.group(1)) if m else 0
        if proc.returncode or count!=8:raise ValueError('public tests failed: '+proc.stderr[-500:])
    except Exception as e:errors.append(type(e).__name__+': '+str(e)[:500])
    report={'release':'0.7.1','gate':'6b0','status':'FAIL_PUBLIC_EVIDENCE_PROBE' if errors else 'PASS_PUBLIC_EVIDENCE_PROBE','full_gate_status':'HOLD_RESERVED_COMPARATIVE_RUNS_AND_SECURITY','package':pkg,'protocol_tests_executed':count,'source_class':'PUBLIC_ATTRIBUTED_PARAPHRASES','independence_verified':False,'reserved_primary_runs_executed':0,'operational_authorization':False,'result':result,'errors':errors};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8'); print(json.dumps({**report,'result':{k:({kk:vv for kk,vv in v.items() if kk not in ('positive','negative')} if k in ('bm25','hybrid') else v) for k,v in result.items()}},indent=2,ensure_ascii=True));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
