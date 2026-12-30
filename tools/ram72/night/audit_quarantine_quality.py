"""Read only the verified BTD receipts and exact hash-bound rows; no release or training."""
import argparse,collections,json,pathlib,re,numpy as np
from verify_night_selfplay import sha,require,REC

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);a=p.parse_args();r=pathlib.Path(a.root).resolve();out=pathlib.Path(a.out);require(not out.exists(),'existing output')
 dt=np.dtype([('occ','<u8'),('pieces','V16'),('cp','<i2'),('wdl','u1'),('stm','u1'),('gid','<u4')]);require(dt.itemsize==REC.size,'record size');totals=collections.defaultdict(collections.Counter);receipts={};games=collections.Counter();wall=collections.Counter();nodes=collections.Counter();reject=collections.Counter();dup=0
 for f in sorted((r/'runs').glob('**/verified.json')):
  v=json.loads(f.read_text());require(v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','status');receipts[str(f.relative_to(r))]=sha(f);dup+=v['dedup']
  for w in v['workers']:
   b=str(w['budget']);games[b]+=w['terminal_games'];wall[b]+=w['wall_seconds'];nodes[b]+=w['nodes'];reject[b]+=w['protected_rejected']
  for name,k in sorted(v['files'].items()):
   m=re.fullmatch(r'QUARANTINE-(train|val)-n(10000|20000)-(mid|end)\.btd',name);require(m is not None,'filename');split,b,ph=m.groups();q=f.parent/name;require(sha(q)==k['sha256'] and q.stat().st_size==k['rows']*dt.itemsize,'hash/rows');x=np.fromfile(q,dtype=dt);require(np.all(x['wdl']<=2) and np.all(x['stm']<=1) and np.all(np.abs(x['cp'].astype(np.int32))<4000),'ranges');c=totals[b];c['rows']+=len(x);c[split]+=len(x);c[ph]+=len(x)
   for i,label in [(0,'stm_loss'),(1,'draw'),(2,'stm_win')]:c[label]+=int(np.count_nonzero(x['wdl']==i))
   c['abs_cp_lt100']+=int(np.count_nonzero(np.abs(x['cp'])<100));c['abs_cp_ge1000']+=int(np.count_nonzero(np.abs(x['cp'])>=1000));c['white_stm']+=int(np.count_nonzero(x['stm']==0));c['score_result_opposite_ge300']+=int(np.count_nonzero(((x['cp']>=300)&(x['wdl']==0))|((x['cp']<=-300)&(x['wdl']==2))))
 report={'status':'VERIFIED_SHARD_SNAPSHOT_QUARANTINE_ONLY','receipts':receipts,'counts_by_budget':{k:dict(v) for k,v in totals.items()},'terminal_games':dict(games),'sum_worker_wall_seconds':dict(wall),'all_attempt_native_nodes':dict(nodes),'known_protected_rejected':dict(reject),'global_dedup_rejected':dup,'total_rows':sum(v['rows'] for v in totals.values()),'limitation':'WDL is actual terminal outcome from STM, score-result contradiction is an audit proxy, not a bad-label rate; wall occupancy is not guaranteed CPU time. All verified output only; no full holdout release.'};out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='receipts'},indent=2))
if __name__=='__main__':main()
