"""Local DEMO runner. Fresh temporary database by default; no user data retained."""
import argparse,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from packages.adapters.store import Database
from packages.application.workspace import WorkspaceService
from apps.api.pcm_5b1 import create_pcm_app
import uvicorn

def make_demo(path):
    s=WorkspaceService(Database(path),ROOT);s.migrate()
    tokens={}
    for name,grants in [('AGENT-A',['READ','CHECK','GUIDE']),('LECTEUR-A',['READ']),('AUTHOR-A',['READ','AUTHOR']),('APPROVER-A',['READ','APPROVE']),('PUBLISHER-A',['READ','PUBLISH'])]:
        tokens[name]=s.provision(name,['R-A'],grants)
    return s,tokens

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--model-dir');p.add_argument('--threads',type=int,default=2);a=p.parse_args();embedder=None
    if a.model_dir:
        from packages.retrieval.local_embedding import LocalEmbedding
        embedder=LocalEmbedding(a.model_dir,a.threads)
        print('Modèle local chargé : '+embedder.identity['model_id'],flush=True)
    with tempfile.TemporaryDirectory(prefix='rekoa-pcm-') as t:
        s,tokens=make_demo(Path(t)/'demo.db');s.create(tokens['AGENT-A'],'SEED-01',{'incident_id':'INC-DEMO-01','report':'Signalement documentaire fictif — DEMO'});s.grant('INC-DEMO-01','AGENT-A','EXPORT');s.grant('INC-DEMO-01','LECTEUR-A','SUMMARY');print('DEMO temporaire. Les dossiers seront supprimés à la fermeture.',flush=True)
        for name,token in tokens.items():print(name+': '+token,flush=True)
        print(f'http://127.0.0.1:{a.port}',flush=True);uvicorn.run(create_pcm_app(s,embedder),host='127.0.0.1',port=a.port,access_log=False)
if __name__=='__main__':main()
