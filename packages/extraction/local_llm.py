import json,os,sys,subprocess,threading
from pathlib import Path
from packages.extraction.model_lock import verify
ROOT=Path(__file__).resolve().parents[2]

def persistent_launch(args, env):
    # CPython Windows venv redirectors have a different PID from the real
    # interpreter. Mirror CPython 3.12 multiprocessing's direct launch.
    env=dict(env)
    exe=sys.executable
    if sys.platform=='win32':
        base=getattr(sys,'_base_executable',None)
        if not base:raise ValueError('INVALID_MODEL_CONFIG')
        if os.path.normcase(base)!=os.path.normcase(exe):
            env['__PYVENV_LAUNCHER__']=exe
            exe=base
    return [exe,*args],env
class LocalLLM:
    kind='REAL_LOCAL_LLM'
    def __init__(self,folder,threads=2,timeout=180,*,persistent=False):
        self.folder=Path(folder).resolve();self.threads=threads;self.timeout=timeout
        if self.folder.is_relative_to(ROOT) or not 1<=threads<=8 or not 1<=timeout<=600:raise ValueError('INVALID_MODEL_CONFIG')
        self.identity=verify(self.folder);self.lock=threading.Lock();self.worker=None
        if persistent:
            from packages.extraction.persistent import Worker
            command,env=persistent_launch([str(ROOT/'tools/llm_persistent_worker.py'),str(self.folder),str(self.threads),sys.prefix],self.environment())
            self.worker=Worker(command,env,ROOT,self.timeout)
    @staticmethod
    def environment():
        names={'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','TMPDIR','SYSTEMDRIVE','COMSPEC','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','LANG','LC_ALL'}
        env={k:v for k,v in os.environ.items() if k.upper() in names};env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONUTF8='1',TOKENIZERS_PARALLELISM='false')
        return env
    def close(self):
        with self.lock:
            if self.worker:self.worker.close()
    def infer(self,clauses):
        if not self.lock.acquire(blocking=False):raise RuntimeError('MODEL_BUSY')
        try:
            # Explicit allowlist, no DB DSN/token, no inherited proxies or HF tokens.
            names={'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','TMPDIR','SYSTEMDRIVE','COMSPEC','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','LANG','LC_ALL'}
            env={k:v for k,v in os.environ.items() if k.upper() in names};env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',PYTHONUTF8='1',TOKENIZERS_PARALLELISM='false')
            payload=[{k:c[k] for k in ('code','quote')} for c in clauses]
            if self.worker:
                import math
                try:
                    d=self.worker.request(payload)
                    if d.get('identity')!=self.identity:raise ValueError('MODEL_IDENTITY_MISMATCH')
                    if d.get('device')!='cpu':raise ValueError('MODEL_DEVICE_MISMATCH')
                    if type(d.get('worker_pid')) is not int or d['worker_pid']!=self.worker.process.pid:raise ValueError('WORKER_PID_MISMATCH')
                    if type(d.get('request_number')) is not int or d['request_number']<1:raise ValueError('WORKER_SEQUENCE_INVALID')
                    if any(type(d.get(k)) not in (int,float) or not math.isfinite(d[k]) or d[k]<0 for k in ('load_ms','inference_ms')):raise ValueError('INVALID_MODEL_METRICS')
                    return d
                except Exception:
                    self.worker._stop();raise
            p=subprocess.run([sys.executable,str(ROOT/'tools/llm_worker.py'),str(self.folder),str(self.threads)],input=json.dumps(payload,ensure_ascii=True),encoding='utf-8',capture_output=True,env=env,cwd=ROOT,timeout=self.timeout,check=False)
            if p.returncode or len(p.stdout)>16000:raise RuntimeError('MODEL_WORKER_FAILED')
            d=json.loads(p.stdout)
            if d['identity']!=self.identity or d['device']!='cpu':raise ValueError('MODEL_IDENTITY_MISMATCH')
            return d
        finally:self.lock.release()
