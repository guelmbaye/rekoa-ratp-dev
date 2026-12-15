"""Explicit operator HTTPS smoke; no credentials, no raw bodies or cookies in report."""
import argparse,json,time,uuid
from pathlib import Path
import httpx
BASE='https://rekoa.e-ntsi.com'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out)
    h={'X-Rekoa-Demo':'1','Origin':BASE};checks={};errors=[];opened=[]
    def check(name,condition):
        checks[name]=bool(condition)
        if not condition:raise AssertionError(name)
    def post(c,path,data):return c.post(path,json=data,headers={**h,'Idempotency-Key':uuid.uuid4().hex})
    try:
        with httpx.Client(base_url=BASE,timeout=240,trust_env=False,follow_redirects=False) as a,httpx.Client(base_url=BASE,timeout=240,trust_env=False,follow_redirects=False) as b:
            try:
                page=a.get('/');check('landing',page.status_code==200 and all(f'data-entry="{e}"' in page.text for e in ('maintenance','ai','escalation')))
                check('no_cache', 'no-store' in page.headers.get('cache-control',''))
                check('admin_blocked',a.get('/admin/status').status_code in (403,404))
                for c,entry,case in ((a,'maintenance','LAB-01'),(b,'ai','LAB-AI-01')):
                    start=time.perf_counter();r=post(c,'/demo/open',{'entry':entry})
                    checks[entry+'_open_ms']=round((time.perf_counter()-start)*1000)
                    if r.status_code==201:opened.append(c)
                    check(entry+'_open',r.status_code==201 and r.json().get('entry_case')==case)
                    cookie=r.headers.get('set-cookie','').lower();check(entry+'_cookie',all(x in cookie for x in ('secure','httponly','samesite=strict')))
                iid='HTTPS-'+uuid.uuid4().hex[:12];check('created',post(a,'/incidents',{'incident_id':iid,'report':'Simulation HTTPS REKOA'}).status_code==201)
                check('isolated',b.get('/incidents/'+iid,headers=h).status_code in (403,404))
                check('restored',a.get('/demo/status',headers=h).json().get('authenticated') is True)
                check('cross_origin_denied',a.post('/demo/reset',headers={**h,'Origin':'https://foreign.example'},json={'scenario':'escalator'}).status_code==403)
                check('logout_a',post(a,'/demo/logout',{}).status_code==200);opened.remove(a)
                check('b_still_active',b.get('/demo/status',headers=h).json().get('authenticated') is True)
            finally:
                for c in opened:
                    try:post(c,'/demo/logout',{})
                    except httpx.HTTPError:errors.append('CLEANUP_FAILED')
    except Exception as exc:errors.append({'type':type(exc).__name__,'stage':str(exc) if isinstance(exc,AssertionError) else 'HTTPS_REQUEST'})
    report={'status':'FAIL_G9C_HTTPS_SMOKE' if errors else 'PASS_G9C_HTTPS_SMOKE','tls_certificate_verification':True,'industrial_validation':False,'real_model_inference_executed':False,'checks':checks,'errors':errors}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2));return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
