"""Pinned official weights; local inventory for ancillary files."""
import hashlib,json
from pathlib import Path
MODEL_ID='Qwen/Qwen2.5-0.5B-Instruct'
REVISION='a338b55dd21219a5f4da42bc11a9313d1a27d4cc'
WEIGHT_SHA='fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe'
FILES=('config.json','generation_config.json','model.safetensors','tokenizer.json','tokenizer_config.json','merges.txt','vocab.json')
LOCK='rekoa-llm-lock.json'
def inventory(folder):
    folder=Path(folder);files={}
    for name in FILES:
        p=folder/name
        if p.is_symlink() or not p.is_file():raise ValueError('MISSING_MODEL_FILE')
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        files[name]={'sha256':h,'bytes':p.stat().st_size}
    if files['model.safetensors']['sha256']!=WEIGHT_SHA:raise ValueError('MODEL_WEIGHT_HASH_MISMATCH')
    return {'model_id':MODEL_ID,'revision':REVISION,'files':files}
def verify(folder):
    folder=Path(folder)
    if {p.name for p in folder.iterdir()}!=set(FILES)|{LOCK}:raise ValueError('UNEXPECTED_MODEL_FILES')
    p=folder/LOCK
    if p.is_symlink() or not p.is_file():raise ValueError('INVALID_LOCK')
    lock=json.loads(p.read_text(encoding='utf-8'));actual=inventory(folder)
    if lock!=actual:raise ValueError('MODEL_LOCK_MISMATCH')
    return actual
