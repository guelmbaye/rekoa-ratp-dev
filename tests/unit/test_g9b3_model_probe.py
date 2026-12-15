"""Diagnostic protocol regression. Model fixtures never count as real inference."""
import copy,socket,threading,time,unittest
import anyio
from unittest.mock import patch
import httpx,uvicorn
from apps.api.demo_9b3 import DemoGateway
from tools.adaptive_g6b2c import History
from tools.probe_g9b3_models import CookieRunner,run_protocol,evaluate
from tests.unit.test_extraction import Fixture as LLM
from tests.unit.test_hybrid import Fixture as Embedding

class Diagnostic(unittest.TestCase):
    def test_evaluation_requires_real_and_overlap(self):
        c={'embedding':{'status':'REAL_LOCAL_INFERENCE','calls':1,'hits':1},'llm':{'model_status':'REAL_LOCAL_LLM','status':'PROPOSALS','proposals':[{'code':'C1','value':True},{'code':'C2','value':False}],'persisted':False,'requires_human_confirmation':True},'first_incident_unchanged':True,'observed_ai_busy':True,'manual_during_inference':{'changed':True,'completed_while_busy':True},'second_ai_request':{'status':429,'code':'AI_BUSY_RETRY_OR_MANUAL','overlap_confirmed':True},'errors':[]}
        self.assertEqual(evaluate(c),(True,'PASS_G9B3_REAL_MODELS_CONCURRENCY_SMOKE'))
        for key,value in [('errors',[{'stage':'manual'}]),('first_incident_unchanged',False)]:
            d=copy.deepcopy(c);d[key]=value;self.assertEqual(evaluate(d)[1],'FAIL_G9B3_REAL_MODELS')
        d=copy.deepcopy(c);d['llm']['model_status']='FIXTURE_ONLY';self.assertEqual(evaluate(d),(False,'FAIL_G9B3_REAL_MODELS'))
        d=copy.deepcopy(c);d['manual_during_inference']['completed_while_busy']=False;self.assertEqual(evaluate(d)[1],'INCONCLUSIVE_G9B3_MODEL_OVERLAP')
        d=copy.deepcopy(c);d['second_ai_request']['status']=200;self.assertEqual(evaluate(d)[1],'FAIL_G9B3_REAL_MODELS')
    def run_fixture(self,fail_manual=False):
        emb=Embedding();llm=LLM(callback=lambda:time.sleep(2));sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(16);base='http://127.0.0.1:'+str(sock.getsockname()[1]);g=DemoGateway(History(),emb,llm,count=0,origin=base,access='open');g.take_admin_secret()
        # Deliberately yield after sending the final body: the unpatched
        # gateway may still hold the session lock when the HTTP client resumes.
        async def delayed_transport(scope,receive,send):
            async def slow_send(message):
                await send(message)
                if scope['type']=='http' and message['type']=='http.response.body' and not message.get('more_body',False):await anyio.sleep(.10)
            await g(scope,receive,slow_send)
        server=uvicorn.Server(uvicorn.Config(delayed_transport,access_log=False,proxy_headers=False,log_level='error'));t=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);t.start()
        try:
            end=time.monotonic()+10
            while not server.started and time.monotonic()<end:time.sleep(.02)
            self.assertTrue(server.started)
            if fail_manual:
                # A bad revision exercises an actual HTTP rejection, not a fabricated response.
                original=CookieRunner.obs
                def stale(self,*args,**kwargs):
                    self.rev-=1;return original(self,*args,**kwargs)
                with patch.object(CookieRunner,'obs',stale):c=run_protocol(base,g,emb)
            else:c=run_protocol(base,g,emb)
            self.assertEqual(c.get('llm',{}).get('model_status'),'FIXTURE_ONLY',c);self.assertEqual(llm.calls,1);self.assertTrue(c['first_incident_unchanged']);self.assertEqual(evaluate(c),(False,'FAIL_G9B3_REAL_MODELS'))
            self.assertEqual((c['second_ai_request']['status'],c['second_ai_request']['code']),(429,'AI_BUSY_RETRY_OR_MANUAL'))
            if fail_manual:
                self.assertEqual(c['errors'][0]['stage'],'manual_during_inference');self.assertEqual(c['errors'][0]['http']['status'],409);self.assertEqual(c['errors'][0]['http']['code'],'STALE_REVISION')
            else:
                self.assertEqual(c['errors'],[]);self.assertTrue(c['manual_during_inference']['changed']);self.assertTrue(c['manual_during_inference']['completed_while_busy'])
        finally:server.should_exit=True;t.join(10);sock.close()
    def test_http_fixture_overlap(self):self.run_fixture()
    def test_http_failure_keeps_llm_result_and_code(self):self.run_fixture(True)
