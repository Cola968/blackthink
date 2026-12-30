"""Read-only fail-closed MID V5 recovery inspection; never publishes, deletes, signals or resumes."""
import argparse,pathlib,sqlite3
from mid_v5_common import *
from controller_mid_v5 import group_members
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=pathlib.Path);p.add_argument('--wave',required=True,type=int);a=p.parse_args();root=a.root.resolve();folder=root/'runs'/f'wave-{a.wave:03d}';pp=folder/'source-plan.json';plan=load(pp);ps=sha(pp);require(plan['wave']==a.wave,'plan wave')
 db=sqlite3.connect(f'file:{root/"night-dedup.sqlite"}?mode=ro',uri=True);require(db.execute('PRAGMA quick_check').fetchone()==('ok',),'DB integrity')
 table=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mid_v5_commits'").fetchone();marker=db.execute('SELECT plan_sha,receipt_sha,status_json FROM mid_v5_commits WHERE wave=?',(a.wave,)).fetchone() if table else None
 stage=folder/'verified-staged';public=folder/'verified';worker_clean=False;survivors={}
 if (folder/'workers-started.json').exists()and(folder/'workers-ended.json').exists():
  x=load(folder/'workers-started.json');y=load(folder/'workers-ended.json')
  try:
   idents=spawn_inventory(plan,folder,x,y);survivors={str(k):group_members(v['pgid'])for k,v in idents.items()};worker_clean=not any(survivors.values())
  except Exception:worker_clean=False
 disposition=crash_state(bool(marker),stage.exists(),public.exists(),worker_clean)
 result=dict(status=disposition,root_external_process_inventory_required=not worker_clean,plan_sha=ps,worker_clean=worker_clean,group_survivors=survivors,marker=bool(marker),stage=stage.exists(),public=public.exists(),reserved_source_gids={str(x['lane']):[z['gid']for z in x['sources']]for x in plan['assignments']})
 if marker and worker_clean and stage.exists()!=public.exists():
  d=stage if stage.exists()else public;v=d/'verified.json';r=load(v);st=json.loads(marker[2]);require(marker[:2]==(ps,sha(v))and r['plan_sha']==ps and st['receipt_sha256']==sha(v)and st['next_wave']==a.wave+1 and r['worker_end_receipt_sha']==sha(folder/'workers-ended.json')and r['worker_start_receipt_sha']==sha(folder/'workers-started.json'),'committed artifact binding')
  require(db.execute('SELECT count(*) FROM seen').fetchone()[0]==sum(st['totals'].values()),'committed DB row total')
  for n,x in r['files'].items():require(sha(d/n)==x['sha256']and(d/n).stat().st_size==32*x['rows'],'committed BTD proof')
  for x in r['workers']:
   q=folder/x['path'];rr=load(q/'receipt.json');require(sha(q/'receipt.json')==x['receipt_sha256']and rr['plan_sha']==ps and rr['engine_context_closed']is True and type(rr['engine_returncode'])is int and rr['engine_returncode']==0 and rr['engine_pgid']==idents[rr['lane']]['pgid']and rr['engine_start_ticks']>0,'worker proof')
   for n,k in [('starts.jsonl','starts_sha256'),('attempts.jsonl','attempts_sha256'),('all-trajectories.jsonl','ledger_sha256')]:require(sha(q/n)==rr[k],'raw journal proof')
  result.update(root_recoverable_marker_status=st,commit_artifacts_hash_verified=True)
 db.close();print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
