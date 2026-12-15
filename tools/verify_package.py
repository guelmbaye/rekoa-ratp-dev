"""Verify a frozen release manifest. No network; no manifest regeneration."""
import argparse, json, hashlib, re
from pathlib import Path

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def ignored(path):
    parts=path.parts
    return any(p in {'.venv','__pycache__','.pytest_cache','node_modules','.git'} for p in parts) or path.suffix=='.pyc' or parts[:2]==('evidence','local')

def verify(root, manifest):
    root=root.resolve(); m=json.loads(manifest.read_text(encoding='utf-8')); rows=m['files']; names=set(); errors=[]
    for row in rows:
        name=row['path']; p=Path(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or name in names or not re.fullmatch('[0-9a-f]{64}',row['sha256']):
            errors.append(f'invalid manifest entry: {name}'); continue
        names.add(name); f=root/p
        if not f.resolve().is_relative_to(root) or f.is_symlink() or not f.is_file(): errors.append(f'missing/unsafe: {name}')
        elif digest(f)!=row['sha256'] or f.stat().st_size!=row['bytes']: errors.append(f'mismatch: {name}')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and not ignored(p.relative_to(root)) and p.resolve()!=manifest.resolve()}
    for name in sorted(actual-names): errors.append(f'unregistered: {name}')
    return {'status':'PASS_PACKAGE' if not errors else 'FAIL_PACKAGE','registered_files':len(rows),'errors':errors}

def main():
    a=argparse.ArgumentParser(); a.add_argument('--manifest',default='manifest.json'); a.add_argument('--root',default='.'); args=a.parse_args(); root=Path(args.root).resolve(); result=verify(root,(root/args.manifest).resolve()); print(json.dumps(result,indent=2)); return 0 if not result['errors'] else 1
if __name__=='__main__': raise SystemExit(main())
