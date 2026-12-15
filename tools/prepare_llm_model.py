import argparse,sys,json,shutil,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from packages.extraction.model_lock import MODEL_ID,REVISION,FILES,LOCK,inventory,verify

def main():
    p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True);a=p.parse_args();dest=Path(a.model_dir).resolve()
    if dest.is_relative_to(ROOT):p.error('Model must be outside package')
    if dest.exists():print(json.dumps(verify(dest),indent=2));return
    from huggingface_hub import hf_hub_download
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='rekoa-llm-') as tmp:
        stage=Path(tmp)/'model';stage.mkdir()
        for name in FILES:shutil.copyfile(hf_hub_download(repo_id=MODEL_ID,filename=name,revision=REVISION,token=False),stage/name)
        lock=inventory(stage);(stage/LOCK).write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8');verify(stage)
        if dest.exists():raise FileExistsError(dest)
        stage.rename(dest)
    print(json.dumps(lock,indent=2))
if __name__=='__main__':main()
