"""Persistent Qwen worker, stdout reserved for bounded JSON lines."""
import os,sys,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
from packages.extraction.model_lock import verify
from packages.extraction.contract import LABELS,parse_label,unique
from tools.llm_worker import SYSTEM

# Save the real protocol stream before importing any model dependencies.
# All other stdout (including native library output on fd 1) goes to stderr.
PHASE='STARTUP'
ERROR_CODES={'WORKER_ENVIRONMENT_MISMATCH','INVALID_THREADS','INVALID_TOKENIZER','INVALID_FRAME','INVALID_INPUT','PROMPT_TOO_LONG',
             'MISSING_MODEL_FILE','MODEL_WEIGHT_HASH_MISMATCH','UNEXPECTED_MODEL_FILES','INVALID_LOCK','MODEL_LOCK_MISMATCH',
             'INVALID_MODEL_OUTPUT','DUPLICATE_KEY'}

def main(protocol):
    global PHASE
    folder=Path(sys.argv[1]);threads=int(sys.argv[2])
    if len(sys.argv)!=4 or os.path.normcase(os.path.realpath(sys.prefix))!=os.path.normcase(os.path.realpath(sys.argv[3])):raise ValueError('WORKER_ENVIRONMENT_MISMATCH')
    if not 1<=threads<=8:raise ValueError('INVALID_THREADS')
    # Load on first process launch, once. Never log the report.
    PHASE="MODEL_LOCK";start=time.perf_counter();identity=verify(folder)
    PHASE="MODEL_IMPORT"
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    torch.set_num_threads(threads)
    PHASE="TOKENIZER_LOAD"
    tok=AutoTokenizer.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False)
    PHASE="MODEL_LOAD"
    model=AutoModelForCausalLM.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False,use_safetensors=True,dtype=torch.float32).eval().to('cpu')
    load_ms=round((time.perf_counter()-start)*1000,2);start=time.perf_counter()
    PHASE="TOKENIZER_CONTRACT"
    variants=[tok.encode(json.dumps({'value':v},separators=(',',':')),add_special_tokens=False) for v in LABELS]
    eos=tok.eos_token_id
    if type(eos) is not int or any(not v for v in variants):raise ValueError('INVALID_TOKENIZER')
    count=0
    while True:
        PHASE="REQUEST_FRAME"
        line=sys.stdin.buffer.readline(32769)
        if not line:return
        if len(line)>32768 or not line.endswith(b'\n'):raise ValueError('INVALID_FRAME')
        req=json.loads(line,object_pairs_hook=unique)
        if type(req) is not dict or set(req)!={'request_id','clauses'} or type(req['request_id']) is not str or len(req['request_id'])!=32:raise ValueError('INVALID_FRAME')
        data=req['clauses']
        if not 1<=threads<=8 or type(data) is not list or not 1<=len(data)<=8:raise ValueError('INVALID_INPUT')
        for c in data:
            if type(c) is not dict or set(c)!= {'code','quote'} or c['code'] not in ('C1','C2','C3') or type(c['quote']) is not str or len(c['quote'])>350:raise ValueError('INVALID_INPUT')
        PHASE="INFERENCE"
        start=time.perf_counter();outputs=[]
        for c in data:
            PHASE="INFERENCE"
            prompt=tok.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':json.dumps(c,ensure_ascii=False).replace('<|','< |')}],tokenize=False,add_generation_prompt=True)
            inp=tok(prompt,return_tensors='pt',add_special_tokens=False);n=inp['input_ids'].shape[-1]
            if n>1024:raise ValueError('PROMPT_TOO_LONG')
            def permitted(batch_id,ids):
                prefix=ids[n:].tolist();next_ids={v[len(prefix)] if len(v)>len(prefix) else eos for v in variants if v[:len(prefix)]==prefix}
                return sorted(next_ids or {eos})
            with torch.inference_mode():
                generated=model.generate(**inp,do_sample=False,max_new_tokens=max(map(len,variants))+1,prefix_allowed_tokens_fn=permitted,eos_token_id=eos,pad_token_id=eos)
            PHASE="OUTPUT_VALIDATION"
            raw=tok.decode(generated[0,n:],skip_special_tokens=True);parse_label(raw);outputs.append(raw)
        count+=1
        result={'outputs':outputs,'identity':identity,'load_ms':load_ms if count==1 else 0.0,'inference_ms':round((time.perf_counter()-start)*1000,2),'device':'cpu','torch':torch.__version__,'worker_pid':os.getpid(),'request_number':count}
        PHASE='RESPONSE_FRAME'
        send(protocol,{'request_id':req['request_id'],'result':result})

def send(protocol,frame):
    protocol.write((json.dumps(frame,ensure_ascii=True)+'\n').encode('ascii'))
    protocol.flush()

def entrypoint():
    sys.stdout.flush()
    with os.fdopen(os.dup(sys.stdout.fileno()),'wb') as protocol:
        os.dup2(sys.stderr.fileno(),sys.stdout.fileno())
        sys.stdout=sys.stderr
        try:
            main(protocol)
        except Exception as exc:
            # Never return report text, paths, credentials or raw third-party logs.
            code=str(exc) if isinstance(exc,ValueError) and str(exc) in ERROR_CODES else 'UNCLASSIFIED'
            send(protocol,{'error':{'stage':PHASE,'type':type(exc).__name__,'code':code}})
            return 1
    return 0
if __name__=='__main__':raise SystemExit(entrypoint())
