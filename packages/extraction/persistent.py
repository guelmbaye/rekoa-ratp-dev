"""Single in-flight request; bounded pipe protocol; kill on error, no automatic replay.
Process separation is not an OS sandbox."""
import json,subprocess,threading,queue,uuid
from packages.extraction.contract import unique,parse_label

STAGES={'STARTUP','MODEL_LOCK','MODEL_IMPORT','TOKENIZER_LOAD','MODEL_LOAD','TOKENIZER_CONTRACT','REQUEST_FRAME','INFERENCE','OUTPUT_VALIDATION','RESPONSE_FRAME'}
TYPES={'ValueError','RuntimeError','TypeError','OSError','FileNotFoundError','PermissionError','ImportError','ModuleNotFoundError','JSONDecodeError','MemoryError','KeyError','AttributeError','AssertionError','OverflowError','UnicodeDecodeError','NotImplementedError','IndexError','TimeoutError'}
CODES={'WORKER_ENVIRONMENT_MISMATCH','INVALID_THREADS','INVALID_TOKENIZER','INVALID_FRAME','INVALID_INPUT','PROMPT_TOO_LONG','MISSING_MODEL_FILE','MODEL_WEIGHT_HASH_MISMATCH','UNEXPECTED_MODEL_FILES','INVALID_LOCK','MODEL_LOCK_MISMATCH','INVALID_MODEL_OUTPUT','DUPLICATE_KEY','UNCLASSIFIED'}
PARENT_CODES=CODES|{'INVALID_MODEL_CONFIG','REQUEST_TOO_LARGE','INVALID_WORKER_FRAME','INVALID_WORKER_BINDING','INVALID_WORKER_RESULT','MODEL_IDENTITY_MISMATCH','MODEL_DEVICE_MISMATCH','WORKER_PID_MISMATCH','WORKER_SEQUENCE_INVALID','INVALID_MODEL_METRICS','RUNTIME_PROBE_FAILED','MODEL_BUSY','MODEL_CLOSED','MODEL_TIMEOUT','WORKER_EOF','WORKER_NON_JSON','INVALID_WORKER_ERROR','EXPLICIT_POLARITY_MISMATCH'}

class WorkerFailure(ValueError):
    def __init__(self,info):
        if type(info) is not dict or set(info)!={'stage','type','code'} or any(type(v) is not str for v in info.values()) or info['stage'] not in STAGES or info['code'] not in CODES:
            raise ValueError('INVALID_WORKER_ERROR')
        self.info={'stage':info['stage'],'type':info['type'] if info['type'] in TYPES else 'OTHER','code':info['code']}
        super().__init__('WORKER_REPORTED_FAILURE')

def safe_error(exc):
    if isinstance(exc,WorkerFailure):return exc.info
    code=str(exc) if str(exc) in PARENT_CODES else 'UNCLASSIFIED'
    return {'stage':'PARENT','type':type(exc).__name__ if type(exc).__name__ in TYPES else 'OTHER','code':code}

class Worker:
    def __init__(self,command,env,cwd,timeout):
        self.command=command;self.env=env;self.cwd=cwd;self.timeout=timeout
        self.process=None;self.lock=threading.Lock();self.closed=False
        self.starts=0
    def _stop(self):
        p=self.process;self.process=None
        if p is None:return
        try:
            if p.poll() is None:p.kill()
            p.wait(timeout=5)
        finally:
            for f in (p.stdin,p.stdout):
                if f:f.close()
    def close(self):
        with self.lock:
            self.closed=True;self._stop()
    def request(self,clauses):
        if not self.lock.acquire(False):raise RuntimeError('MODEL_BUSY')
        try:
            if self.closed:raise RuntimeError('MODEL_CLOSED')
            if self.process is not None and self.process.poll() is not None:self._stop()
            if self.process is None:
                self.process=subprocess.Popen(self.command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=self.env,cwd=self.cwd)
                self.starts+=1
            p=self.process;rid=uuid.uuid4().hex
            msg=(json.dumps({'request_id':rid,'clauses':clauses},ensure_ascii=True)+'\n').encode()
            if len(msg)>32768:raise ValueError('REQUEST_TOO_LARGE')
            result=queue.Queue(maxsize=1)
            def exchange():
                try:
                    p.stdin.write(msg);p.stdin.flush()
                    line=p.stdout.readline(16001)
                    if not line:raise ValueError('WORKER_EOF')
                    if not line.endswith(b'\n') or len(line)>16000:raise ValueError('INVALID_WORKER_FRAME')
                    try:data=json.loads(line,object_pairs_hook=unique)
                    except (ValueError,UnicodeError):raise ValueError('WORKER_NON_JSON') from None
                    if type(data) is dict and set(data)=={'error'}:raise WorkerFailure(data['error'])
                    if type(data) is not dict or set(data)!={'request_id','result'} or data['request_id']!=rid:raise ValueError('INVALID_WORKER_BINDING')
                    result.put((True,data['result']))
                except Exception as e:result.put((False,e))
            t=threading.Thread(target=exchange,daemon=True);t.start()
            try:ok,d=result.get(timeout=self.timeout)
            except queue.Empty:raise TimeoutError('MODEL_TIMEOUT')
            if not ok:raise d
            if type(d) is not dict or not isinstance(d.get('outputs'),list) or len(d['outputs'])!=len(clauses):raise ValueError('INVALID_WORKER_RESULT')
            for v in d['outputs']:parse_label(v)
            return d
        except Exception:
            self._stop();raise
        finally:self.lock.release()
