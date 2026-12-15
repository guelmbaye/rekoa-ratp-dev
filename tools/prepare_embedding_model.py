"""Explicit ONLINE provisioning; never called from runtime. Pin repository revision and weights."""
import argparse,sys,json,shutil,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from packages.retrieval.local_embedding import MODEL_ID,REVISION,FILES,inventory,verify_lock

def main():
    p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True);a=p.parse_args();dest=Path(a.model_dir).resolve()
    if dest.is_relative_to(ROOT): p.error('Store model outside the source package')
    if dest.exists():
        print(json.dumps(verify_lock(dest),indent=2));return 0
    from huggingface_hub import hf_hub_download
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='rekoa-model-') as t:
        stage=Path(t)/'model';stage.mkdir()
        for name in FILES:
            source=hf_hub_download(repo_id=MODEL_ID,filename=name,revision=REVISION,token=False)
            shutil.copyfile(source,stage/name)
        lock=inventory(stage);(stage/'rekoa-model-lock.json').write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8');verify_lock(stage)
        if dest.exists(): raise FileExistsError(dest)
        stage.rename(dest)
    print(json.dumps(lock,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
