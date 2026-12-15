"""Native environment validation for G0. No image pulls, no npm network, no OT.
The imported original lock is bound to the SHA-256 reported by the operator.
A derived lock changes only the root engines declaration, never the dependency.
"""
import base64, hashlib, json, os, platform, re, secrets, shutil, subprocess, sys, tempfile, time, uuid
from pathlib import Path

ORIGINAL_LOCK_SHA = '558d09518881c780dfa6602d499243a92e1eb172c32a084fbb5a57d2b1c0827c'
NODES = {'v22.16.0', 'v24.22.1'}
DIGEST = re.compile(r'(?:docker\.io/library/|library/)?postgres@sha256:[0-9a-f]{64}\Z')

def sha(data): return hashlib.sha256(data).hexdigest()

def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError(f'duplicate key: {k}')
        result[k]=v
    return result

def load(data): return json.loads(data, object_pairs_hook=unique_pairs)

def normalize_lock(raw, package, expected_sha=ORIGINAL_LOCK_SHA):
    if sha(raw)!=expected_sha: raise ValueError('Original npm lock SHA-256 differs from the reported hash')
    lock=load(raw)
    if lock.get('lockfileVersion')!=3 or set(lock.get('packages',{}))!={'','node_modules/typescript'}:
        raise ValueError('Expected npm lock v3 and exactly one dependency')
    top=lock['packages']['']; dep=lock['packages']['node_modules/typescript']
    for k in ('name','version','devDependencies'):
        if top.get(k)!=package.get(k): raise ValueError(f'Lock/package mismatch: {k}')
    if lock.get('name')!=package['name'] or lock.get('version')!=package['version']:
        raise ValueError('Lock header mismatch')
    if top.get('engines')!={'node':'22.16.0'}: raise ValueError('Unexpected original engines')
    if dep.get('version')!='5.8.3' or dep.get('resolved')!='https://registry.npmjs.org/typescript/-/typescript-5.8.3.tgz' or dep.get('dev') is not True:
        raise ValueError('Unexpected TypeScript dependency')
    if any(dep.get(k) for k in ('dependencies','optionalDependencies','peerDependencies','hasInstallScript','link')):
        raise ValueError('Unexpected dependency or install script')
    integrity=dep.get('integrity','')
    if not integrity.startswith('sha512-') or len(base64.b64decode(integrity[7:],validate=True))!=64:
        raise ValueError('Invalid SHA-512 SRI')
    top['engines']=package['engines']
    return (json.dumps(lock,indent=2,ensure_ascii=False)+'\n').encode(), integrity

def run(cmd,cwd,env=None,timeout=90):
    try:
        r=subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
        return {'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}
    except (OSError,subprocess.TimeoutExpired) as e: return {'exit_code':None,'error':str(e)}

def require(r,label):
    if r['exit_code']!=0: raise RuntimeError(label+' failed: '+str(r.get('error') or r.get('stderr') or r.get('stdout'))[:1200])
    return r['stdout'].strip()

def npm_launcher(node):
    # Invoke npm-cli.js via node, not a .cmd shell wrapper on Windows.
    n=Path(node).resolve(); npm=shutil.which('npm') or shutil.which('npm.cmd')
    paths=[n.parent/'node_modules/npm/bin/npm-cli.js', n.parent/'../lib/node_modules/npm/bin/npm-cli.js']
    if npm: paths.append(Path(npm).resolve())
    for p in paths:
        if p.is_file() and p.resolve().name=='npm-cli.js': return str(p.resolve())
    raise RuntimeError('npm-cli.js not found next to Node or npm symlink')

def web_check(root,work,lockpath):
    result={}; node=shutil.which('node')
    if not node: raise RuntimeError('Node absent')
    version=require(run([node,'--version'],root),'Node version')
    if version not in NODES: raise RuntimeError('Unsupported Node version: '+version)
    npm=npm_launcher(node)
    npmver=require(run([node,npm,'--version'],root),'npm version')
    package=load((root/'apps/web/package.json').read_bytes())
    raw=lockpath.read_bytes(); derived,sri=normalize_lock(raw,package)
    for name in ('package.json','tsconfig.json'): shutil.copy2(root/'apps/web'/name,work/name)
    shutil.copytree(root/'apps/web/src',work/'src')
    (work/'package-lock.json').write_bytes(derived)
    result.update(node=version,npm=npmver,source_lock_sha256=sha(raw),derived_lock_sha256=sha(derived),typescript_integrity=sri)
    result['npm_ci']=run([node,npm,'ci','--offline','--ignore-scripts','--no-audit','--no-fund','--engine-strict'],work,timeout=180)
    require(result['npm_ci'],'npm ci offline (populate the cache on an authorized preparation host if necessary)')
    if (work/'package-lock.json').read_bytes()!=derived: raise RuntimeError('npm modified derived lock')
    tsc=work/'node_modules/typescript/bin/tsc'
    result['tsc_version']=run([node,tsc,'--version'],work)
    if require(result['tsc_version'],'TypeScript version')!='Version 5.8.3': raise RuntimeError('Unexpected compiler version')
    result['typecheck']=run([node,tsc,'--noEmit','-p','tsconfig.json'],work)
    require(result['typecheck'],'TypeScript compilation')
    result['status']='PASS'
    return result,derived

def docker_check(root,work,pinned=None):
    docker=shutil.which('docker')
    if not docker: raise RuntimeError('Docker absent')
    d=lambda *args,**kw:run([docker,*args],work,**kw)
    # Check current engine and Compose. The pinned digest must already be local.
    host=os.environ.get('DOCKER_HOST')
    if not host:
        ctx=require(d('context','show'),'Docker context')
        host=require(d('context','inspect',ctx,'--format','{{.Endpoints.docker.Host}}'),'Docker context endpoint')
    if not host.startswith(('npipe://','unix://')): raise RuntimeError('Only a local Docker socket is permitted')
    engine=require(d('info','--format','{{.ServerVersion}}'),'Docker engine')
    compose=require(d('compose','version'),'Compose version')
    tag=pinned or 'postgres:16'
    image=load(require(d('image','inspect',tag),'Local PostgreSQL image'))[0]
    if pinned:
        if not DIGEST.fullmatch(pinned) or pinned not in image.get('RepoDigests',[]): raise RuntimeError('Pinned image digest absent')
        ref=pinned
    else:
        refs=sorted(x for x in image.get('RepoDigests',[]) if DIGEST.fullmatch(x))
        if not refs: raise RuntimeError('Local postgres:16 has no official repository digest')
        ref=refs[0]
    locked=load(require(d('image','inspect',ref),'Digest lookup'))[0]
    if locked['Id']!=image['Id']: raise RuntimeError('Digest and local image ID mismatch')
    project='rekoag0'+uuid.uuid4().hex[:16]
    env=os.environ.copy(); env['REKOA_POSTGRES_IMAGE']=ref; env['REKOA_DEV_DB_PASSWORD']=secrets.token_hex(24)
    # Prevent inherited Compose settings from changing the scope of the test.
    for k in list(env):
        if k.startswith('COMPOSE_'): env.pop(k)
    envfile=work/'empty.env'; envfile.write_text('',encoding='utf-8')
    compose_file=root/'deploy/compose/compose.yaml'
    base=['compose','--project-name',project,'--env-file',str(envfile),'-f',str(compose_file),'--profile','dev']
    def c(*args,**kw): return d(*base,*args,env=env,**kw)
    result={'engine':engine,'compose':compose,'image_digest':ref,'image_id':image['Id'],'project':project}
    try:
        result['up']=c('up','-d','--pull','never','--no-build',timeout=180); require(result['up'],'Compose up')
        deadline=time.monotonic()+90
        while True:
            ready=c('exec','-T','postgres','pg_isready','-h','127.0.0.1','-U','rekoa_demo','-d','rekoa_demo',timeout=10)
            if ready['exit_code']==0: break
            if time.monotonic()>=deadline: raise RuntimeError('PostgreSQL readiness timeout')
            time.sleep(2)
        result['readiness']=ready
        cid=require(c('ps','-q','postgres'),'Container lookup')
        if not re.fullmatch('[0-9a-f]{12,64}',cid): raise RuntimeError('Unexpected container ID')
        # Inspect only selected fields, never persist environment passwords.
        result['running_image_id']=require(d('inspect','--format','{{.Image}}',cid),'Container image')
        if result['running_image_id']!=image['Id']: raise RuntimeError('Running image differs from digest-pinned image')
        bindings=load(require(d('inspect','--format','{{json .HostConfig.PortBindings}}',cid),'Port bindings'))
        if bindings: raise RuntimeError('Unexpected published port')
        networks=load(require(d('inspect','--format','{{json .NetworkSettings.Networks}}',cid),'Networks'))
        if set(networks)!={project+'_isolated'}: raise RuntimeError('Unexpected network attachment')
        internal=require(d('network','inspect','--format','{{.Internal}}',project+'_isolated'),'Internal network')
        if internal!='true': raise RuntimeError('Network not internal')
        result.update(no_published_ports=True,internal_network=True)
        result['sql']=c('exec','-T','postgres','psql','-X','-v','ON_ERROR_STOP=1','-U','rekoa_demo','-d','rekoa_demo','-Atc',"SELECT current_setting('server_version_num'), current_database(), 1")
        line=require(result['sql'],'SQL query')
        if not re.fullmatch(r'16\d{4}\|rekoa_demo\|1',line): raise RuntimeError('Unexpected SQL result: '+line)
    except Exception as e:
        result['error']=str(e)
    finally:
        # Only this UUID-named test project and its disposable volume are removed.
        result['cleanup']=c('down','--volumes',timeout=120)
    if result['cleanup']['exit_code']!=0:
        result['cleanup_error']='Cleanup failed; inspect only project '+project
    result['status']='FAIL' if 'error' in result or 'cleanup_error' in result else 'PASS'
    return result

def verify_environment(root,lockpath):
    local=root/'evidence/local'; local.mkdir(parents=True,exist_ok=True)
    envlock=local/'environment-lock.json'; frozen_lock=local/'package-lock.validated.json'
    result={'status':'HOLD_ENVIRONMENT_VALIDATION','platform':platform.platform(),'checks':{}}
    try:
        previous=load(envlock.read_bytes()) if envlock.exists() else None
        if previous and (previous.get('release')!='0.1.1' or not DIGEST.fullmatch(previous.get('postgres_image_digest',''))): raise ValueError('Invalid existing environment lock')
        with tempfile.TemporaryDirectory(prefix='g0-',dir=local) as temp:
            work=Path(temp); web=work/'web'; web.mkdir()
            try:
                web_result,derived=web_check(root,web,lockpath); result['checks']['web']=web_result
                if previous and previous.get('derived_npm_lock_sha256')!=sha(derived): raise RuntimeError('Existing environment lock differs from derived npm lock')
            except Exception as e: result['checks']['web']={'status':'FAIL','error':str(e)}
            db=work/'db'; db.mkdir()
            try: result['checks']['docker']=docker_check(root,db,previous.get('postgres_image_digest') if previous else None)
            except Exception as e: result['checks']['docker']={'status':'FAIL','error':str(e)}
        if all(result['checks'][k]['status']=='PASS' for k in ('web','docker')):
            w=result['checks']['web']; d=result['checks']['docker']
            lock={'release':'0.1.1','node':w['node'],'npm':w['npm'],'typescript':'5.8.3','typescript_integrity':w['typescript_integrity'],'source_npm_lock_sha256':w['source_lock_sha256'],'derived_npm_lock_sha256':w['derived_lock_sha256'],'postgres_image_digest':d['image_digest'],'postgres_image_id':d['image_id']}
            if previous and previous!=lock: raise RuntimeError('Environment changed from saved lock; review before re-locking')
            frozen_lock.write_bytes(derived); envlock.write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
            result['status']='PASS_ENVIRONMENT'; result['lock']=lock
    except Exception as e: result['error']=str(e)
    return result
