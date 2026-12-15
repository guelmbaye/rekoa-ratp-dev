"""Disposable synthetic workspace; PostgreSQL only with explicitly supplied test DSN."""
import argparse,os,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.demo_g4b import demo
from apps.api.pcm_5e4 import create_pcm_app
from packages.retrieval.local_embedding import LocalEmbedding
from packages.retrieval.postgres_rank import extension_info
import uvicorn
from packages.extraction.local_llm import LocalLLM

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--model-dir');p.add_argument('--llm-dir');p.add_argument('--threads',type=int,default=2);p.add_argument('--postgres',action='store_true');a=p.parse_args();dsn=os.getenv('REKOA_TEST_POSTGRES_DSN') if a.postgres else None
    if a.postgres and not dsn:p.error('Dedicated disposable REKOA_TEST_POSTGRES_DSN required')
    e=LocalEmbedding(a.model_dir,a.threads) if a.model_dir else None
    with demo(dsn) as (s,tokens):
        if dsn:print('PostgreSQL vector:',extension_info(s.db),flush=True)
        s.create(tokens['AGENT-A'],'SEED-01',{'incident_id':'INC-DEMO-01','report':"La référence de l'équipement est lisible. La fiche de suivi est indisponible."});s.grant('INC-DEMO-01','AGENT-A','EXPORT');s.grant('INC-DEMO-01','LECTEUR-A','SUMMARY')
        print('DEMO temporaire. Les dossiers seront supprimés à la fermeture.',flush=True)
        for name,t in tokens.items():print(name+': '+t,flush=True)
        llm=LocalLLM(a.llm_dir,a.threads,persistent=True) if a.llm_dir else None
        app=create_pcm_app(s,e,llm)
        from tools.seed_g5e4 import seed_information
        seed_information(app.state.information,tokens)
        print(f'http://127.0.0.1:{a.port}',flush=True)
        try:uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False)
        finally:
            if llm:llm.close()
if __name__=='__main__':main()
