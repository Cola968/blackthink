#!/usr/bin/env python3
'''Freeze a separate development-validation set from audited source validation games.
Sealed 1k reference never evaluated/tuned here; only its exclusion identifiers read.
No training permission. New files only.
'''
import argparse,collections,hashlib,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent; ROOT=D.parent
sys.path[:0]=[str(ROOT/'blackthink-audit/.deps'),str(ROOT/'kaggle-pilot-source/tools')]
import chess,nnue_pack as pk

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def need(ok,msg):
 if not ok: raise ValueError(msg)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cohort',type=Path,required=True);p.add_argument('--sha',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--count',type=int,default=5000);a=p.parse_args()
 need(not a.out.exists() and 1000<=a.count<=10000,'fresh output and bounded sample')
 cr=a.cohort/'COHORT_RECEIPT.json';need(sha(cr)==a.sha,'cohort receipt SHA');c=read(cr)
 keys=set();games=set()
 for name,field in [('TRAIN','train_sha256'),('REFERENCE_RESERVED','reference_sha256')]:
  f=a.cohort/(name+'.jsonl');need(sha(f)==c[field],'cohort data SHA')
  for l in f.open():
   x=json.loads(l);keys.add(x['network_symmetry_sha256']);games.add(x['game_id'])
 outbins=collections.defaultdict(list);seen=set();eligible=0;excluded=collections.Counter();sources=[]
 for s in c['source_shards']:
  d=ROOT/'bt-feature-audit/dot-night-40k'/f"shard-{s['shard']:04d}"; f=d/'retained-candidate.jsonl';r=d/'REPORT.json';u=d/'FINAL-AUDIT.json';m=d/'pack-uniform40k/manifest.json'
  need(sha(f)==s['candidate_sha256'] and sha(r)==s['report_sha256'] and sha(u)==s['audit_sha256'] and sha(m)==s['classic_pack_sha256'],'source receipt mismatch')
  need(pk.verify_pack(m.parent)['rows']==s['rows'],'packed row count')
  manifest=read(m);stream={int(Path(z['file']).stem.split('-')[1]):(m.parent/z['file']).read_bytes() for z in manifest['files'] if z['split']=='validation'};parts=collections.Counter();total=0
  for l in f.open():
   x=json.loads(l)
   if x['split']!='validation':continue
   total+=1; q=int(x['position_id'][:16],16)%4; j=parts[q];parts[q]+=1;b=chess.Board(x['fen']);k=x['network_symmetry_sha256'];g=x['game_id']
   need(k not in seen and b.is_valid() and x['teacher_requested_nodes']==40000 and 0<x['teacher_actual_nodes']<=40000,'source duplicate / invalid row')
   seen.add(k);need(pk.pack_board(b,x['score_cp'],pk.wdl_of(x['result_stm']),g)==stream[q][j*32:(j+1)*32],'source byte comparison')
   if k in keys or g in games:excluded['frozen_train_or_reference_position_or_game']+=1;continue
   outbins[(x['phase'],'white' if b.turn else 'black')].append(x);eligible+=1
  need(total==s['rows']['validation'],'source validation count')
  sources.append(s)
 need(eligible>=a.count,'not enough eligible development rows')
 quotas={k:a.count*len(v)//eligible for k,v in outbins.items()};remaining=a.count-sum(quotas.values())
 for k in sorted(outbins,key=lambda k:(-(a.count*len(outbins[k])%eligible),k))[:remaining]:quotas[k]+=1
 out=[]
 for k,v in sorted(outbins.items()):out.extend(sorted(v,key=lambda x:hashlib.sha256(('SF19-DEVVAL-20261224-v1:'+x['network_symmetry_sha256']).encode()).digest())[:quotas[k]])
 out.sort(key=lambda x:hashlib.sha256(('SF19-DEVVAL-ORDER:'+x['network_symmetry_sha256']).encode()).digest())
 need(len(out)==a.count and len({x['network_symmetry_sha256'] for x in out})==a.count and not keys&{x['network_symmetry_sha256'] for x in out} and not games&{x['game_id'] for x in out},'disjointness')
 a.out.mkdir();path=a.out/'DEVVAL.jsonl'
 with path.open('x') as f:
  for x in out:f.write(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n')
 result={'status':'FROZEN_RESEARCH_DEVVAL_ONLY','cohort_sha256':a.sha,'devval_count':len(out),'devval_sha256':sha(path),'unique_games':len({x['game_id'] for x in out}),'strata':{str(k):v for k,v in quotas.items()},'eligible':eligible,'excluded':dict(excluded),'sources':sources,'train_game_overlap':0,'reference_game_overlap':0,'holdout_and_cross_cloud_pending':True,'train_authorization':False,'research_only':True,'target_policy':'common fixed SF19 20k; raw CP and WDL preserved, not sealed reference'}
 rec=a.out/'DEVVAL_RECEIPT.json';rec.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print('DEVVAL_RECEIPT_SHA256',sha(rec),json.dumps({k:v for k,v in result.items() if k!='sources'},sort_keys=True))
if __name__=='__main__':main()
