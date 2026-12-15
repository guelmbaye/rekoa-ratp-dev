"""Local CPU MiniLM inference. No download or network API in the runtime.
Model acquisition is an explicit separate operator action. OS egress isolation is G7.
"""
import os, json, hashlib, threading
from pathlib import Path
from math import isfinite

MODEL_ID='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
REVISION='e8f8c211226b894fcb81acc59f3b34ba3efd5f42'
WEIGHT_SHA='eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b'
FILES=('config.json','model.safetensors','tokenizer.json','tokenizer_config.json','special_tokens_map.json')
DIMENSION=384
MAX_TOKENS=128


def file_hash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def inventory(directory):
    directory=Path(directory).resolve(strict=True)
    if not directory.is_dir(): raise ValueError('MODEL_DIRECTORY_REQUIRED')
    rows={}
    for name in FILES:
        p=directory/name
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(directory): raise ValueError('MODEL_FILE_MISSING_OR_UNSAFE')
        rows[name]={'sha256':file_hash(p),'bytes':p.stat().st_size}
    if rows['model.safetensors']['sha256']!=WEIGHT_SHA: raise ValueError('MODEL_WEIGHT_HASH_MISMATCH')
    if any((directory/n).exists() for n in ('pytorch_model.bin','modeling_bert.py','adapter_config.json')): raise ValueError('UNEXPECTED_MODEL_ARTIFACT')
    config=json.loads((directory/'config.json').read_text(encoding='utf-8'))
    if config.get('model_type')!='bert' or config.get('hidden_size')!=DIMENSION or config.get('auto_map'): raise ValueError('MODEL_CONFIG_MISMATCH')
    return {'model_id':MODEL_ID,'revision':REVISION,'files':rows}


def verify_lock(directory):
    directory=Path(directory).resolve(strict=True)
    p=directory/'rekoa-model-lock.json'
    if p.is_symlink(): raise ValueError('UNSAFE_MODEL_LOCK')
    expected=json.loads(p.read_text(encoding='utf-8'))
    actual=inventory(directory)
    if actual!=expected: raise ValueError('MODEL_LOCK_MISMATCH')
    return actual


class LocalEmbedding:
    kind='REAL_LOCAL_MODEL'
    def __init__(self,directory,threads=2):
        self.path=Path(directory).resolve(strict=True); self.identity=verify_lock(self.path)
        # Set offline flags before importing optional dependencies. No credentials are required.
        os.environ['HF_HUB_OFFLINE']='1'; os.environ['TRANSFORMERS_OFFLINE']='1'; os.environ['HF_HUB_DISABLE_TELEMETRY']='1'; os.environ['TOKENIZERS_PARALLELISM']='false'
        import torch
        from transformers import AutoModel, AutoTokenizer
        torch.set_num_threads(max(1,min(int(threads),4)))
        self.torch=torch
        self.tokenizer=AutoTokenizer.from_pretrained(str(self.path),local_files_only=True,trust_remote_code=False,use_fast=True)
        self.model=AutoModel.from_pretrained(str(self.path),local_files_only=True,trust_remote_code=False,use_safetensors=True).to('cpu').eval()
        # Check after loading to detect an ordinary mid-load file mutation.
        if verify_lock(self.path)!=self.identity: raise ValueError('MODEL_CHANGED_DURING_LOAD')
        self.lock=threading.Lock();self.calls=0
    def encode(self,texts):
        if not isinstance(texts,list) or not 1<=len(texts)<=65 or any(type(t) is not str or not t.strip() or len(t)>12000 for t in texts): raise ValueError('INVALID_EMBEDDING_INPUT')
        with self.lock,self.torch.inference_mode():
            all_vectors=[]
            for offset in range(0,len(texts),8):
                batch=texts[offset:offset+8]
                data=self.tokenizer(batch,padding=True,truncation=False,return_tensors='pt')
                if data['input_ids'].shape[1]>MAX_TOKENS: raise ValueError('EMBEDDING_INPUT_TOO_LONG')
                output=self.model(**data).last_hidden_state
                mask=data['attention_mask'].unsqueeze(-1).expand(output.size()).float()
                pooled=(output*mask).sum(1)/mask.sum(1).clamp(min=1e-9)
                values=self.torch.nn.functional.normalize(pooled,p=2,dim=1).tolist()
                if len(values)!=len(batch) or any(len(v)!=DIMENSION or any(not isfinite(x) for x in v) for v in values): raise ValueError('INVALID_MODEL_OUTPUT')
                all_vectors.extend(values)
            self.calls+=1
            return all_vectors
