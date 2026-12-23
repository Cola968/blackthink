#!/usr/bin/env python3
"""Freeze four 25k extension segments from already generated source; no search."""
import argparse,collections as co,hashlib,json,random,re,sys,tarfile
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
EXPORT='92a5941900be9a36b1200d5e280429a0c84e3832176a321b452f2495f57fb0ef'
SEED=2026122417;TARGET=100000;CAP=24;SEG=25000
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def rows(p,x):
 with p.open('w') as f:
  for v in x:f.write(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n')
def choose(pool,first_counts,first_strata,eligible,target=TARGET):
 rng=random.Random(SEED);groups=co.defaultdict(list);counts=co.Counter(first_counts);actual=co.Counter(first_strata)
 def strat(x):return (x['phase'],min(3,abs(x['original_cp'])//250))
 desired=co.Counter(strat(x) for x in pool);desired.update(first_strata)
 for x in pool:groups[x['game_index']].append(x)
 order=sorted(groups);rng.shuffle(order)
 for x in groups.values():rng.shuffle(x)
 chosen=[]
 for _ in range(CAP):
  for gi in order:
   if counts[gi]>=CAP:continue
   while groups[gi]:
    j=min(range(len(groups[gi])),key=lambda j:actual[strat(groups[gi][j])]/desired[strat(groups[gi][j])])
    x=groups[gi].pop(j)
    if eligible(x):chosen.append(x);counts[gi]+=1;actual[strat(x)]+=1;break
   if len(chosen)==target:return chosen
 return chosen
def main():
 import chess
 p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,default=Path('/kaggle/input'));p.add_argument('--first-status-sha',required=True);p.add_argument('--output',type=Path,default=Path('/kaggle/working/BT-EXTENSION-PLAN'));a=p.parse_args()
 need(re.fullmatch('[a-f0-9]{64}',a.first_status_sha),'pin verified first uniform status SHA')
 firsts=[x.parent for x in a.inputs.rglob('STATUS.json') if sha(x)==a.first_status_sha];need(len(firsts)==1,'first uniform receipt unavailable')
 first=firsts[0];r=read(first/'STATUS.json');need(r['status']=='TECHNICAL_CANDIDATES_QUARANTINED' and r['train_authorization'] is False and r['base_manifest_sha256']==BASE and r['candidate_counts']['train']==40000,'wrong first uniform receipt')
 need(sha(first/'MATCHED_SOURCE_MANIFEST.json')==r['matched_source_manifest_sha256'],'first source receipt mismatch')
 group=read(first/'MATCHED_SOURCE_MANIFEST.json')
 need(sha(first/'PREDECLARED_CANDIDATES.jsonl')==group['selection_sha256'] and sha(first/'MATCHED_LABEL_LEDGER.jsonl')==r['matched_ledger_sha256'] and sha(first/'TRAIN_LABEL_RESULTS.jsonl')==r['train_label_results_sha256'] and sha(first/'VALIDATION_SOURCE_MANIFEST.json')==r['validation_source_manifest_sha256'],'first artifacts differ')
 need(sha(first/'pack-original'/'manifest.json')==r['pack_A_sha256'] and sha(first/'pack-uniform40k'/'manifest.json')==r['pack_B_sha256'],'first pack identity differs')
 initial=[json.loads(line) for line in (first/'PREDECLARED_CANDIDATES.jsonl').read_text().splitlines()];initial={x['position_id']:x for x in initial if x['split']=='train'};need(len(initial)==40000,'first IDs incomplete')
 sources=sorted({x.parent for x in a.inputs.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in sources:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'source integrity mismatch')
 sys.path.insert(0,str(src/'tools'));import nnue_data as nd,nnue_pack as pk
 basepaths=[x.parent for x in a.inputs.rglob('manifest.json') if sha(x)==BASE];need(basepaths,'corrected base missing');base=basepaths[0];bm=read(base/'manifest.json');need(pk.verify_pack(base)['rows']=={'train':197613,'validation':22489},'base row mismatch')
 ep=list(a.inputs.rglob('corrected-export.tar.gz'));need(len(ep)==1,'corrected export missing')
 def keys(b):return {pk.network_key(pk.pack_board(q,0,255,0)) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 pool=[];seen=set();initial_seen=set();first_counts=co.Counter();first_strata=co.Counter();blocked=set();replayed=co.Counter()
 with tarfile.open(ep[0],'r:gz') as t:
  raw=t.extractfile('corrected-export/manifest.json').read();need(digest(raw)==EXPORT and bm['source_manifest_sha256']==EXPORT,'export identity mismatch');em=json.loads(raw)
  for entry in sorted(em['files'],key=lambda x:0 if x['file'].startswith('validation-') else 1):
   name=entry['file'];split=name.split('-')[0];data=t.extractfile('corrected-export/'+name).read();need(digest(data)==entry['sha256'],'export shard hash mismatch')
   shard=Path(name).stem+'.btd';packed=(base/shard).read_bytes();off=0
   for line in data.splitlines():
    row=json.loads(line);b=chess.Board(row['fen']);need(b.is_valid() and nd.position_id(b)==row['position_id'],'position mismatch')
    rec=pk.pack_board(b,row['score_cp'],pk.wdl_of(row['result_stm']),row['game_index']);key=pk.network_key(rec)
    if key in seen:continue
    seen.add(key);need(packed[off:off+32]==rec,'source replay mismatch');replayed[split]+=1
    if split=='train':
     x={'position_id':row['position_id'],'game_index':row['game_index'],'ply':row['ply'],'network_key_sha256':digest(key),'shard':shard,'offset':off,'phase':row['phase'],'original_cp':row['score_cp'],'fen':row['fen']}
     if x['position_id'] in initial:
      old=initial[x['position_id']];need(all(x[k]==old[k] for k in ('game_index','ply','network_key_sha256','phase')),'initial membership differs')
      initial_seen.add(x['position_id']);blocked.update(keys(b));first_counts[x['game_index']]+=1;first_strata[(x['phase'],min(3,abs(x['original_cp'])//250))]+=1
     else:pool.append(x)
    else:blocked.update(keys(b)) # no old base validation symmetric overlap (conservative)
    off+=32
   need(off==len(packed),'base replay size mismatch')
 need(dict(replayed)==bm['rows'] and initial_seen==set(initial),'missing initial/base rows')
 # Fresh validation in the initial run is key-disjoint from all base positions;
 # still derive its exact network identity and four symmetry variants and verify.
 vfile=first/'VALIDATION_SOURCE.jsonl';vm=read(first/'VALIDATION_SOURCE_MANIFEST.json')
 need(sha(vfile)==vm['source_rows_sha256'],'validation receipt mismatch')
 for line in vfile.read_text().splitlines():
  x=json.loads(line);b=chess.Board(x['fen']);need(nd.position_id(b)==x['position_id'],'validation identity mismatch');blocked.update(keys(b))
 exclusion=co.Counter()
 def eligible(x):
  k=keys(chess.Board(x['fen']))
  if k&blocked:exclusion['known_or_new_symmetry']+=1;return False
  blocked.update(k);return True
 chosen=choose(pool,first_counts,first_strata,eligible);need(len(chosen)==TARGET,'not enough new capped candidates; do not lower gates')
 for x in chosen:x.pop('fen') # no reference or source FEN in plan
 chosen.sort(key=lambda x:(digest(('BT-EXT-20261224'+x['position_id']).encode()),x['position_id']))
 need(not a.output.exists(),'no overwrite');a.output.mkdir()
 segments=[]
 for i in range(4):
  subset=chosen[i*SEG:(i+1)*SEG];need(len(subset)==SEG,'segment size mismatch');path=a.output/f'SEGMENT-{i}.jsonl';rows(path,subset);segments.append({'id':i,'file':path.name,'rows':len(subset),'sha256':sha(path),'nominal_nodes':SEG*40000})
 result={'status':'FROZEN_EXTENSION_PLAN_QUARANTINED','train_authorization':False,'historical_holdout':'PENDING','source_commit':C,'base_manifest_sha256':BASE,'base_export_manifest_sha256':EXPORT,'first_status_sha256':a.first_status_sha,'first_matched_ledger_sha256':r['matched_ledger_sha256'],'first_validation_source_manifest_sha256':r['validation_source_manifest_sha256'],'initial_candidates':40000,'additional_candidates':TARGET,'total_predeclared_candidates':40000+TARGET,'game_cap':CAP,'seed':SEED,'segments':segments,'candidate_exclusions':dict(exclusion),'limitation':'All extension positions are exact corrected-base train subset. V1/V2 selected-reference exclusion derives from those studies’ base-disjointness; verify both receipts before execution. Historical full inventory unverified. No new validation or reference data generated.'}
 write(a.output/'EXTENSION_PLAN.json',result);print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
