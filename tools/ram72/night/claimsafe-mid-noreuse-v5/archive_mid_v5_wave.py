"""Private archive of one immutable completed MID V5 wave; root-run only."""
import argparse,pathlib,json,hashlib,zipfile
from mid_v5_common import *
def main():
 p=argparse.ArgumentParser();p.add_argument('--wave-dir',required=True,type=pathlib.Path);p.add_argument('--receipt-sha',required=True);p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args();d=a.wave_dir.resolve();v=d/'verified/verified.json';require(sha(v)==a.receipt_sha,'verified receipt hash');r=load(v)
 require(r['schema']=='RAM72_CLAIMSAFE_VERIFIED_MIDV5'and r['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'and sha(d/'source-plan.json')==r['plan_sha']and sha(d/'workers-ended.json')==r['worker_end_receipt_sha']and sha(d/'workers-started.json')==r['worker_start_receipt_sha'],'receipt binding')
 plan=load(d/'source-plan.json');end=load(d/'workers-ended.json');idents=spawn_inventory(plan,d,load(d/'workers-started.json'),end);require(plan['scope']=='QUARANTINE_ONLY'and plan['binding']==r['mid_binding']and end['all_worker_groups_empty']and not end['launch_failed'],'scope/process proof')
 files={v.relative_to(d).as_posix():a.receipt_sha}
 for n in ('source-plan.json','workers-started.json','workers-ended.json'):files[n]=sha(d/n)
 for lane in idents:
  for n in (f'spawn-intent-{lane}.json',f'spawn-receipt-{lane}.json'):files[n]=sha(d/n)
 for n,x in r['files'].items():
  f=d/'verified'/n;require(sha(f)==x['sha256']and f.stat().st_size==32*x['rows'],'BTD file');files[f.relative_to(d).as_posix()]=x['sha256']
 require(sum(x['rows']for x in r['files'].values())==sum(r['budgets'].values())==r['policy_counts']['admitted_candidates']-r['dedup'],'row conservation')
 require(len(r['workers'])==len(plan['assignments']) and all(x['exit']==0 and not x['group_survivors']for x in end['results']),'worker inventory')
 for w,ass in zip(r['workers'],plan['assignments']):
  q=d/w['path'];f=q/'receipt.json';require(w['path']==f"worker-{ass['lane']}"and sha(f)==w['receipt_sha256'],'worker receipt');x=load(f);require(x['plan_sha']==r['plan_sha']and x['budget']==w['budget']==ass['budget']and x['attempts']==w['attempts']and x['engine_context_closed']is True and type(x['engine_returncode'])is int and x['engine_returncode']==0 and x['engine_pgid']==idents[ass['lane']]['pgid']and x['engine_start_ticks']>0,'worker scope')
  files[f.relative_to(d).as_posix()]=w['receipt_sha256']
  for n,k in [('starts.jsonl','starts_sha256'),('attempts.jsonl','attempts_sha256'),('all-trajectories.jsonl','ledger_sha256')]:
   f=q/n;require(sha(f)==x[k],'journal hash');files[f.relative_to(d).as_posix()]=x[k]
  f=d/f"{w['path']}.log";files[f.relative_to(d).as_posix()]=sha(f)
 manifest=dict(status='ARCHIVED_MID_V5_QUARANTINE_ONLY_NO_TRAINING',wave=plan['wave'],receipt_sha=a.receipt_sha,plan_sha=r['plan_sha'],binding=r['mid_binding'],budget_counts=r['budgets'],counts=r['counts'],source_coverage_by_budget=r['source_coverage_by_budget'],files_sha256=files)
 require(not a.out.exists(),'archive exists')
 with zipfile.ZipFile(a.out,'x',zipfile.ZIP_DEFLATED,compresslevel=5)as z:
  for n in files:z.write(d/n,n)
  z.writestr('archive-manifest.json',json.dumps(manifest,sort_keys=True,indent=2)+'\n')
 with zipfile.ZipFile(a.out)as z:
  require(z.testzip()is None,'archive CRC')
  for n,h in files.items():require(hashlib.sha256(z.read(n)).hexdigest()==h and sha(d/n)==h,'archive hash')
 print(json.dumps(dict(manifest,archive_sha=sha(a.out),archive_bytes=a.out.stat().st_size)))
if __name__=='__main__':main()
