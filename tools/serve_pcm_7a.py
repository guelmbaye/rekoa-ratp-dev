"""Local training only; optional real public outage CSV remains informational."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.demo_g4b import demo
from tools.maintenance_g6b2b import seed
from tools.adaptive_g6b2c import History
from apps.api.pcm_7a import create_pcm_app
from packages.application.technical_memory_diff import seed_publication
import uvicorn

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--outage-csv');a=p.parse_args()
    history=History(a.outage_csv)
    with demo() as (s,t):
        app=create_pcm_app(s,history);seed_publication(app.state.information,t);token=seed(s,app,t)
        print('REKOA G7a — ATELIER FICTIF — aucune intervention réelle. Base temporaire.',flush=True)
        print('Historique informatif : '+history.summary()['status'],flush=True);print('AGENT-A: '+token,flush=True)
        uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False)
if __name__=='__main__':main()
