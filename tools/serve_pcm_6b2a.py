"""Loopback, disposable, READ-only public historical replay. No models required."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.demo_g4b import demo
from apps.api.pcm_5e4 import create_pcm_app
from tools.historical_replay_g6b2a import seed
import uvicorn

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    with demo() as (s,t):
        app=create_pcm_app(s);reader,_,rows=seed(s,app,t)
        print('REKOA — Reconstitutions historiques, consultation uniquement. Aucune intervention.',flush=True)
        for r in rows: print(r['incident_id'],r['issue'],r['reason_codes'],flush=True)
        print('HISTORY-A: '+reader,flush=True);print(f'http://127.0.0.1:{a.port}',flush=True)
        uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False)
if __name__=='__main__':main()
