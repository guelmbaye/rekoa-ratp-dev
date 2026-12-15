"""Local administrator migration and grants. Prior manage_g3 CLI for accounts."""
import argparse,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from packages.adapters.store import Database
from packages.application.workspace import WorkspaceService

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['migrate','grant','revoke']); p.add_argument('--incident');p.add_argument('--actor');p.add_argument('--permission',choices=['SUMMARY','EXPORT']);a=p.parse_args();dsn=os.environ.get('REKOA_DATABASE_URL')
    if not dsn:p.error('REKOA_DATABASE_URL required')
    s=WorkspaceService(Database(dsn,postgres=True,schema=os.environ.get('REKOA_DB_SCHEMA','public')),ROOT)
    if a.action=='migrate':s.migrate();print('MIGRATIONS_001_002_003_OK');return
    if not all((a.incident,a.actor,a.permission)):p.error('incident, actor and permission required')
    s.grant(a.incident,a.actor,a.permission,a.action=='grant');print('ACCESS_UPDATED')
if __name__=='__main__':main()
