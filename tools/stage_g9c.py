"""Stage only verified release files; no remote operation."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_package import verify

def git(*args,**kwargs):return subprocess.run(['git',*args],cwd=ROOT,check=True,**kwargs)
def main():
    r=verify(ROOT,ROOT/'manifest.json')
    if r['errors']:raise SystemExit('PACKAGE_INTEGRITY_FAILED')
    if Path(git('rev-parse','--show-toplevel',capture_output=True,text=True).stdout.strip()).resolve()!=ROOT:raise SystemExit('NOT_RELEASE_REPO_ROOT')
    paths=[x['path'] for x in json.loads((ROOT/'manifest.json').read_text())['files']]+['manifest.json'];allowed=set(paths)
    tracked=set(git('ls-files','-z',capture_output=True,text=True).stdout.rstrip('\0').split('\0'))- {''}
    if tracked-allowed:raise SystemExit('UNEXPECTED_TRACKED_FILES')
    if subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode!=0:raise SystemExit('INDEX_NOT_CLEAN')
    git('add','--pathspec-from-file=-','--pathspec-file-nul',input='\0'.join(paths)+'\0',text=True)
    print('STAGED_MANIFEST_FILES',len(paths))
if __name__=='__main__':main()
