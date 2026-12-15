"""Evaluator-side export. Only the initial task is distributed to an approach.
Scripted answers are held separately by the operator; oracle stays in private workspace.
No claim of process-level isolation: operator must enforce separate accounts/folders.
"""
import argparse,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.benchmark_g6c import verify_freeze,workspace,dump,sha,require

def task_packet(f,plan):
    # Checkpoint IDs can themselves leak answer structure; exclude them.
    return {k:f[k] for k in ('case_id','task','initial_snapshot','corpus_variant','actor_role','rights','available_observations','budget_ms')}|{'run_id':plan['run_id'],'approach':plan['approach'],'repetition':plan['repetition']}
def export(w,receipt,out,rid):
    r,fixtures,_,_=verify_freeze(w,receipt);w=workspace(w);out=Path(out).resolve();require(not out.is_relative_to(w) and not out.is_relative_to(ROOT) and not w.is_relative_to(out) and not ROOT.is_relative_to(out),'separate participant folder required');plan=next((x for x in r['schedule'] if x['run_id']==rid),None);require(plan is not None,'unknown run');out.mkdir(parents=True,exist_ok=False);dump(out/'task.json',task_packet(fixtures[plan['case_id']],plan));return {'status':'TASK_EXPORTED_NO_ORACLE','run_id':rid,'task_sha256':sha(out/'task.json')}
def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--receipt',required=True);p.add_argument('--out-dir',required=True);p.add_argument('--run-id',required=True);a=p.parse_args();print(json.dumps(export(a.workspace,a.receipt,a.out_dir,a.run_id),indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
