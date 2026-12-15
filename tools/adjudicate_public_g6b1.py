"""Score reviewer decisions separately; never convert model citations into semantic proof."""
import argparse,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.public_answers_g6b1 import read,write,review_sheet,digest

def adjudicate(result,reviews):
    expected={(r['mode'],r['id']):r for r in review_sheet(result)}
    seen={}
    for r in reviews:
        k=(r['mode'],r['id']); e=expected.get(k)
        if e is None or k in seen or r['answer']!=e['answer'] or r['citations']!=e['citations']:raise ValueError('review binding mismatch')
        if r['verdict'] not in ('SUPPORTED_COMPLETE','INCORRECT_OR_INCOMPLETE') or not isinstance(r['reason'],str) or not r['reason'].strip():raise ValueError('review incomplete')
        seen[k]=r['verdict']
    if set(seen)!=set(expected):raise ValueError('review coverage')
    out={}
    for m,v in result.items():
        positive=sum(d['answerable'] and d['status']=='ANSWER' and d['all_citations_relevant'] and seen.get((m,d['id']))=='SUPPORTED_COMPLETE' for d in v['details'])
        negative=v['correct_negative_abstentions'];out[m]={'correct_positive':positive,'correct_negative_abstentions':negative,'exact_total':positive+negative,'total':v['answerable']+v['unanswerable'],'negative_answers':v['negative_answers']}
    return out

def main():
    a=argparse.ArgumentParser();a.add_argument('--report',required=True);a.add_argument('--review',required=True);a.add_argument('--out',default='evidence/local/gate6b1_adjudicated.json');a.add_argument('--reviewer',required=True);args=a.parse_args();out=(ROOT/args.out).resolve()
    if not out.is_relative_to(ROOT/'evidence/local') or not args.reviewer.strip():raise ValueError('configuration')
    report=read(args.report);review=read(args.review)
    if report['status']!='PASS_PUBLIC_QA_EXECUTED' or review['report_name']!=Path(args.report).name:raise ValueError('report binding')
    result={'status':'PUBLIC_QA_ADJUDICATED_EXPLORATORY','independence_verified':False,'reviewer_declared':args.reviewer,'report_sha256':digest(args.report),'review_sha256':digest(args.review),'result':adjudicate(report['result'],review['reviews'])}
    write(out,result);print(json.dumps(result,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
