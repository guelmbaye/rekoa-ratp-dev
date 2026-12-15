"""Offline analysis of a locally exported Transit Lab CSV; no operational authority.
Source: MTA feed, Transit Lab archive (CC BY 4.0). No downloads or network.
An outage absent from the feed is not confirmed repaired. Distinct reported start
strings are only candidate episode boundaries, not diagnosis or verified recurrence.
"""
import argparse,csv,hashlib,io,json
from datetime import datetime,timezone
from collections import defaultdict,Counter
from pathlib import Path
SOURCE='https://docs.transitlab.nyc/datasets/elevator-outages/'
REQUIRED={'row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return'}
EVENTS={'baseline','added','changed','removed'}
def parse_time(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    # Transit Lab documents observed_at as UTC timestamp; SQL CSV may omit zone.
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
def analyze(raw):
    if not raw or len(raw)>32*1024*1024:raise ValueError('CSV empty or exceeds 32 MiB')
    r=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),strict=True)
    if not r.fieldnames or not REQUIRED<=set(r.fieldnames) or len(r.fieldnames)!=len(set(r.fieldnames)):raise ValueError('invalid CSV columns')
    groups=defaultdict(list);seen={};counts=Counter();missing=0
    for row in r:
        if None in row or any(row[k] is None for k in REQUIRED):raise ValueError('malformed CSV row')
        v={k:row[k].strip() for k in REQUIRED};rid=v['row_id']
        if not rid or not v['equipment'] or v['event'] not in EVENTS or v['is_upcoming'].lower() not in ('true','false','0','1'):raise ValueError('invalid outage row')
        if rid in seen:
            if row!=seen[rid]:raise ValueError('conflicting row ID')
            counts['duplicates']+=1;continue
        seen[rid]=row;at=parse_time(v['observed_at']);counts[v['event']]+=1
        if v['is_upcoming'].lower() in ('true','1'):counts['planned_excluded']+=1;continue
        if not v['outage_start']:missing+=1;continue
        groups[(v['equipment'],v['outage_start'])].append((at,rid,v))
    if not seen:raise ValueError('no data rows')
    episodes=[]
    for (equipment,start),rows in sorted(groups.items()):
        rows.sort(key=lambda x:(x[0],x[1]));latest=rows[-1][0];last_events={v['event'] for at,_,v in rows if at==latest}
        status='AMBIGUOUS_AT_LAST_TIMESTAMP' if len(last_events)>1 else 'NO_LONGER_REPORTED' if last_events=={'removed'} else 'LAST_OBSERVATION_REPORTED'
        episodes.append({'equipment':equipment,'reported_start_text':start,'first_observed_utc':rows[0][0].isoformat(),'last_observed_utc':latest.isoformat(),'last_feed_status':status,'row_ids':[rid for _,rid,_ in rows],'reported_reasons':sorted({v['reason'] for _,_,v in rows if v['reason']}),'estimated_returns_as_reported':sorted({v['estimated_return'] for _,_,v in rows if v['estimated_return']}),'resolution_verified':False,'operational_authorization':False})
    by=defaultdict(list)
    for e in episodes:by[e['equipment']].append(e['reported_start_text'])
    return {'status':'PASS_LOCAL_CSV_ANALYSIS','source':SOURCE,'attribution':'Transit Lab NYC, based on MTA elevator/escalator feed; CC BY 4.0; adapted offline by ENTSI','input_sha256':hashlib.sha256(raw).hexdigest(),'input_origin':'OPERATOR_SUPPLIED_NOT_AUTHENTICATED','unique_rows':len(seen),'event_counts':dict(counts),'missing_start_excluded':missing,'candidate_episodes':episodes,'possible_recurrence':[{'equipment':k,'distinct_reported_start_texts':v,'confirmed_recurrence':False} for k,v in sorted(by.items()) if len(v)>1],'verified_repairs':0,'not_authorization':True,'limitations':['Feed changes are not maintenance tickets.','Missing rows and removal do not prove restoration.','Reported start strings are not normalized into actual outage episodes.','No provenance authentication beyond local byte digest.']}
def main():
    p=argparse.ArgumentParser();p.add_argument('--csv',required=True);p.add_argument('--out',default='evidence/local/outage_history.json');a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=(root/a.out).resolve()
    if not out.is_relative_to(root/'evidence/local'):p.error('output must be in evidence/local')
    f=Path(a.csv);raw=f.read_bytes() if f.stat().st_size<=32*1024*1024 else b''
    result=analyze(raw);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('candidate_episodes','possible_recurrence')}|{'candidate_episode_count':len(result['candidate_episodes']),'possible_recurrence_count':len(result['possible_recurrence'])},indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
