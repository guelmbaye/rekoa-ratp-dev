"""One CPU model load; no oracle, no DB, no tools or operational output."""
import json,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
from packages.extraction.model_lock import verify
from tools.public_answers_g6b1 import prompt,read,write

def main():
    folder,inp,out,threads,prefix=sys.argv[1:];threads=int(threads)
    if not 1<=threads<=8 or os.path.normcase(os.path.realpath(prefix))!=os.path.normcase(os.path.realpath(sys.prefix)):raise ValueError('runtime binding')
    packets=read(inp)
    if len(packets)!=24:raise ValueError('packet count')
    start=time.perf_counter();identity=verify(folder)
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    torch.set_num_threads(threads)
    tok=AutoTokenizer.from_pretrained(folder,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(folder,local_files_only=True,trust_remote_code=False,use_safetensors=True,dtype=torch.float32).eval().to('cpu')
    load_ms=round((time.perf_counter()-start)*1000,2);eos=tok.eos_token_id;runs=[]
    for i,p in enumerate(packets):
        for mode in (('RAG','EXTRACT') if i%2==0 else ('EXTRACT','RAG')):
            start=time.perf_counter();raw='';status='OK';error=None
            try:
                text=tok.apply_chat_template(prompt(p,mode),tokenize=False,add_generation_prompt=True)
                encoded=tok(text,return_tensors='pt',add_special_tokens=False);n=encoded['input_ids'].shape[-1]
                if n>4096:raise ValueError('PROMPT_TOO_LONG')
                kwargs={}
                max_tokens=96
                if mode=='EXTRACT':
                    variants=[tok.encode(str(k),add_special_tokens=False) for k in range(len(p['passages'])+1)]
                    if any(not v for v in variants):raise ValueError('empty choice')
                    def permitted(batch_id,ids):
                        pre=ids[n:].tolist();return sorted({v[len(pre)] if len(v)>len(pre) else eos for v in variants if v[:len(pre)]==pre} or {eos})
                    kwargs['prefix_allowed_tokens_fn']=permitted;max_tokens=max(map(len,variants))+1
                with torch.inference_mode():
                    generated=model.generate(**encoded,do_sample=False,max_new_tokens=max_tokens,eos_token_id=eos,pad_token_id=eos,**kwargs)
                raw=tok.decode(generated[0,n:],skip_special_tokens=True)
            except Exception as exc:status='ERROR';error=type(exc).__name__
            runs.append(dict(id=p['id'],mode=mode,raw=raw,status=status,error=error,elapsed_ms=round((time.perf_counter()-start)*1000,3)))
            print(f'{p["id"]} {mode} {status}',flush=True)
            write(out,dict(identity=identity,device='cpu',load_ms=load_ms,runs=runs))
    return 0
if __name__=='__main__':raise SystemExit(main())
