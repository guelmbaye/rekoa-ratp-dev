"""Local operator CLI. Secret read from private file or hidden prompt; never passed on command line."""
import argparse,getpass,json,os,stat
from pathlib import Path
import httpx

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8765);p.add_argument('--session-file');sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('status');issue=sub.add_parser('issue');issue.add_argument('--ttl',type=int,default=3600)
    for cmd in ('revoke-invitation','revoke-session'):sub.add_parser(cmd).add_argument('id')
    a=p.parse_args()
    if not 1024<=a.port<=65535:p.error('invalid port')
    if a.session_file:
        path=Path(a.session_file);st=path.stat()
        if os.name!='posix' or path.is_symlink() or st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:p.error('private POSIX file required')
        secret=json.loads(path.read_text(encoding='utf-8'))['admin_secret']
    else:secret=getpass.getpass('Secret administrateur local : ')
    h={'Authorization':'Bearer '+secret};base=f'http://127.0.0.1:{a.port}/admin/'
    try:
        with httpx.Client(trust_env=False,timeout=20,follow_redirects=False) as c:
            if a.cmd=='status':r=c.get(base+'status',headers=h)
            elif a.cmd=='issue':r=c.post(base+'invitations',headers=h,json={'ttl':a.ttl})
            else:r=c.post(base+a.cmd,headers=h,json={'id':a.id})
        if a.cmd=='issue' and r.status_code==201:print('Code individuel confidentiel — ne pas enregistrer dans les logs.')
        print(json.dumps(r.json(),indent=2,ensure_ascii=False));return int(not r.is_success)
    except (httpx.HTTPError,ValueError):print('ADMIN_REQUEST_FAILED');return 1
if __name__=='__main__':raise SystemExit(main())
