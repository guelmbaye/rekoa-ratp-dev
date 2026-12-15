"""Disposable loopback training workspace, never connect to a real PCM."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed
from apps.api.pcm_6b2b import create_pcm_app
from packages.retrieval.local_embedding import LocalEmbedding
import uvicorn
def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--model-dir');a=p.parse_args()
    with demo() as (s,t):
        app=create_pcm_app(s,LocalEmbedding(a.model_dir,2) if a.model_dir else None);token=seed(s,app,t)
        print('ATELIER FICTIF — aucune intervention réelle. Base temporaire.',flush=True);print('AGENT-A: '+token,flush=True)
        uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False)
if __name__=='__main__':main()
