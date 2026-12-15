import json,sys,os,time,threading,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from packages.extraction.persistent import Worker,safe_error,WorkerFailure
from packages.extraction.local_llm import LocalLLM,persistent_launch
from tools.eval_g5e2 import baseline,evaluate,score

CHILD="""import sys,json,os,time
n=0
for line in sys.stdin:
    d=json.loads(line); n+=1; q=d['clauses'][0]['quote']
    if q=='hang':time.sleep(20)
    if q=='crash':sys.exit(4)
    if q=='structured':print(json.dumps({'error':{'stage':'MODEL_LOAD','type':'ValueError','code':'UNCLASSIFIED'}}),flush=True);continue
    if q=='baderror':print(json.dumps({'error':{'stage':'secret','type':'ValueError','code':'secret'}}),flush=True);continue
    if q=='bad':print('not json',flush=True);continue
    if q=='oversize':print('x'*17000,flush=True);continue
    rid='wrong' if q=='wrong' else d['request_id']
    result={'outputs':['{"value":"TRUE"}']*len(d['clauses']),'pid':os.getpid(),'n':n}
    if q=='invalid':result['outputs']=['{"value":"GUIDE"}']
    print(json.dumps({'request_id':rid,'result':result}),flush=True)
"""
class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.w=Worker([sys.executable,'-u','-c',CHILD],LocalLLM.environment(),None,2)
        self.addCleanup(self.w.close)
    def req(self,q='ok'):return self.w.request([{'code':'C1','quote':q}])
    def test_reuse(self):
        a,b=self.req(),self.req();self.assertEqual(a['pid'],b['pid']);self.assertEqual(b['n'],2);self.assertEqual(self.w.starts,1)
    def test_crash_restart(self):
        self.req()
        with self.assertRaises(Exception):self.req('crash')
        self.assertIsNone(self.w.process);self.assertEqual(self.req()['n'],1);self.assertEqual(self.w.starts,2)
    def test_timeout_restart(self):
        self.req()
        with self.assertRaises(TimeoutError):self.req('hang')
        self.assertIsNone(self.w.process);self.assertEqual(self.req()['n'],1)
    def test_wrong_binding(self):
        with self.assertRaises(ValueError):self.req('wrong')
        self.assertIsNone(self.w.process);self.assertEqual(self.req()['n'],1)
    def test_bad_json(self):
        with self.assertRaises(ValueError):self.req('bad')
        self.assertIsNone(self.w.process)
    def test_oversize(self):
        with self.assertRaises(ValueError):self.req('oversize')
        self.assertIsNone(self.w.process)
    def test_invalid_label(self):
        with self.assertRaises(ValueError):self.req('invalid')
        self.assertIsNone(self.w.process)
    def test_structured_failure(self):
        with self.assertRaises(WorkerFailure) as cm:self.req('structured')
        self.assertEqual(safe_error(cm.exception),{'stage':'MODEL_LOAD','type':'ValueError','code':'UNCLASSIFIED'})
        self.assertIsNone(self.w.process);self.assertEqual(self.req()['n'],1)
    def test_invalid_failure(self):
        with self.assertRaisesRegex(ValueError,'INVALID_WORKER_ERROR'):self.req('baderror')
        self.assertIsNone(self.w.process)
    def test_safe_error(self):
        self.assertEqual(safe_error(ValueError('private report or path'))['code'],'UNCLASSIFIED')
        self.assertEqual(safe_error(ValueError('WORKER_NON_JSON'))['code'],'WORKER_NON_JSON')
    def test_real_entrypoint_protocol(self):
        # Run the actual worker entrypoint with an injected loader that emits noise.
        # No weights required. Validate the real pipe redirection and error frame.
        code="from tools import llm_persistent_worker as w; import os; w.main=lambda stream: (print('noise',flush=True),os.write(1,b'native noise'),w.send(stream,{'request_id':'test','result':{}})); raise SystemExit(w.entrypoint())"
        import subprocess
        p=subprocess.run([sys.executable,'-c',code],capture_output=True,env=LocalLLM.environment(),timeout=10)
        self.assertEqual(p.returncode,0);self.assertEqual(json.loads(p.stdout),{'request_id':'test','result':{}})
        self.assertIn(b'noise',p.stderr);self.assertIn(b'native noise',p.stderr)
    def test_close(self):
        self.req();p=self.w.process;self.w.close();self.assertIsNotNone(p.poll())
        with self.assertRaises(RuntimeError):self.req()
    def test_busy(self):
        self.w.lock.acquire()
        try:
            with self.assertRaisesRegex(RuntimeError,'MODEL_BUSY'):self.req()
        finally:self.w.lock.release()
        self.assertEqual(self.w.starts,0)
    def test_env(self):
        with patch.dict(os.environ,{'REKOA_TEST_POSTGRES_DSN':'secret','HF_TOKEN':'secret','HTTPS_PROXY':'secret'}):
            e=LocalLLM.environment();self.assertNotIn('REKOA_TEST_POSTGRES_DSN',e);self.assertNotIn('HF_TOKEN',e);self.assertNotIn('HTTPS_PROXY',e);self.assertEqual(e['HF_HUB_OFFLINE'],'1')
    def test_default_cold(self):
        with tempfile.TemporaryDirectory() as d,patch('packages.extraction.local_llm.verify',return_value={}):
            self.assertIsNone(LocalLLM(d).worker)
    def test_identity_guard(self):
        with tempfile.TemporaryDirectory() as d,patch('packages.extraction.local_llm.verify',return_value={}):
            llm=LocalLLM(d,persistent=True);self.addCleanup(llm.close)
            with patch.object(llm.worker,'request',return_value={'identity':{'forged':True},'device':'cpu'}):
                with self.assertRaises(ValueError):llm.infer([{'code':'C1','quote':'ok'}])
class RuntimeBindingTests(unittest.TestCase):
    def test_windows_redirector_launch(self):
        with patch.object(sys,'platform','win32'),patch.object(sys,'executable','C:/venv/Scripts/python.exe'),patch.object(sys,'_base_executable','C:/Python312/python.exe'):
            command,env=persistent_launch(['worker.py'],{'PATH':'safe'})
        self.assertEqual(command,['C:/Python312/python.exe','worker.py'])
        self.assertEqual(env['__PYVENV_LAUNCHER__'],'C:/venv/Scripts/python.exe')
        self.assertEqual(env['PATH'],'safe')
    def test_non_windows_launch(self):
        with patch.object(sys,'platform','linux'):
            command,env=persistent_launch(['worker.py'],{})
        self.assertEqual(command,[sys.executable,'worker.py']);self.assertNotIn('__PYVENV_LAUNCHER__',env)
    def test_actual_runtime_binding(self):
        from tools.probe_g5e2_worker import runtime_probe
        d=runtime_probe();self.assertEqual(d['status'],'PASS_RUNTIME_BINDING');self.assertEqual(d['popen_pid'],d['worker_pid']);self.assertTrue(d['prefix_matches']);self.assertTrue(d['executable_matches'])
    def test_wrong_worker_pid_rejected(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d,patch('packages.extraction.local_llm.verify',return_value={}):
            llm=LocalLLM(d,persistent=True);self.addCleanup(llm.close)
            llm.worker.process=SimpleNamespace(pid=123)
            with patch.object(llm.worker,'request',return_value={'identity':{},'device':'cpu','worker_pid':456,'request_number':1}),patch.object(llm.worker,'_stop') as stop:
                with self.assertRaisesRegex(ValueError,'WORKER_PID_MISMATCH'):llm.infer([{'code':'C1','quote':'ok'}])
                stop.assert_called_once()
            llm.worker.process=None
    def test_runtime_prefix_guard(self):
        import subprocess
        root=Path(__file__).resolve().parents[2]
        command,env=persistent_launch([str(root/'tools/llm_persistent_worker.py'),'unused','2',str(root/'not-the-venv')],LocalLLM.environment())
        p=subprocess.run(command,env=env,capture_output=True,timeout=20)
        self.assertNotEqual(p.returncode,0);self.assertEqual(json.loads(p.stdout)['error']['code'],'WORKER_ENVIRONMENT_MISMATCH')
class EvalTests(unittest.TestCase):
    def test_dataset(self):
        r=evaluate();self.assertEqual(r['cases'],24);self.assertFalse(r['independent']);self.assertEqual(len({x['id'] for x in r['rows']}),24);self.assertNotIn('llm',r['totals']);self.assertEqual(r['totals']['baseline']['errors'],0)
    def test_missing_candidates_count(self):
        r=evaluate();x=next(x for x in r['rows'] if x['id']=='N21');self.assertEqual(x['candidate_count'],0);self.assertEqual(x['baseline']['fn'],2)
    def test_duplicate_score(self):
        a={'code':'C1','label':'TRUE'};self.assertEqual(score([a,a],[a]),{'tp':1,'fp':0,'fn':1,'exact':False})
    def test_wrong_polarity_score(self):
        self.assertEqual(score([{'code':'C1','label':'TRUE'}],[{'code':'C1','label':'FALSE'}]),{'tp':0,'fp':1,'fn':1,'exact':False})
