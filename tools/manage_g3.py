"""Local trusted admin. No web provisioning endpoint. Never log issued bearer tokens."""
import argparse,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from packages.adapters.store import Database
from packages.application.knowledge import GovernedService

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['migrate','provision','revoke']); p.add_argument('--actor'); p.add_argument('--roles',nargs='+',default=['R-A']); p.add_argument('--grants',nargs='+',default=['READ','CHECK','GUIDE']); a=p.parse_args(); dsn=os.environ.get('REKOA_DATABASE_URL')
    if not dsn: p.error('REKOA_DATABASE_URL required')
    db=Database(dsn,postgres=True,schema=os.environ.get('REKOA_DB_SCHEMA','public'))
    service=GovernedService(db,Path(__file__).resolve().parents[1])
    if a.action=='migrate': service.knowledge.migrate(); print('MIGRATIONS_001_002_OK'); return
    if not a.actor: p.error('--actor required')
    if a.action=='provision': print(service.provision(a.actor,a.roles,a.grants))
    else: service.revoke(a.actor); print('REVOKED')
if __name__=='__main__': main()
