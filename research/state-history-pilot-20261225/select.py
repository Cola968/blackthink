#!/usr/bin/env python3
"""Frozen P0 replacement diagnostic only; no training release or dataset transfer."""
from pathlib import Path
import hashlib,json,heapq,collections,numpy as np,chess
P=Path('.').resolve();B=P.parents[1];S=B/'gen17-night'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
lists={'kaggle-partial-holdout/tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd','kaggle-partial-holdout/tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8','gen17-night/day25-crosscloud/claude-1114/available-claude-union-v4.u64':'89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f'}
receipt=S/'day25-crosscloud/claude-1114/REPORT.json'
expected=json.load(receipt.open())['union_sha256']
assert lists['gen17-night/day25-crosscloud/claude-1114/available-claude-union-v4.u64']==expected
lists['gen17-night/static-tech-fresh-20261225/full-path-digests.u64']='5aaf9dca2cea2ec742a07c3b606a3ce9b46a4d7a97c0bc8f7a9f09eb27e567a4'
for f,h in lists.items():assert sha(B/f)==h,(f,sha(B/f),h)
union=np.unique(np.concatenate([np.fromfile(B/f,'<u8')for f in lists]))
prev_keys=set();prev_games=set();prev_receipts={}
for f in [B/'gen17-teacher-strategy-20261225/FROZEN-COHORT.jsonl',B/'gen17-teacher-strategy-confirm-20261225/FROZEN-COHORT.jsonl',S/'GEN17-DEEP-TEACHER-10K-QUARANTINE/FROZEN-COHORT.jsonl',S/'GEN17-DEEP-STAGED-10K-QUARANTINE/FROZEN-COHORT.jsonl']:
 prev_receipts[f.relative_to(B).as_posix()]=sha(f)
 for l in f.open():
  r=json.loads(l);prev_keys.add(r['network_symmetry_sha256']);prev_games.add(r['game_id'])
m=json.load(M.open());a=json.load(A.open());jobs=[j for j in m['shards']if j['name']in a['shards']];assert len(jobs)==411
# Evenly spaced 32 shard indices independent of candidate evaluations.
jobs=[jobs[i*(len(jobs)-1)//31]for i in range(32)];assert len({j['name']for j in jobs})==32
pools={k:[] for k in ['ep','castle','halfmove50','repeat_pool','zero_clock','ordinary']}
counts=collections.Counter();sources={};seed=202612251719
def rank(s):return ''.join('.'*int(c)if c.isdigit()else c for c in s)
def rights(board):
 ranks=board.split('/');b=rank(ranks[0]);w=rank(ranks[-1])
 return ''.join(k for k,t in [('K',w[4]=='K'and w[7]=='R'),('Q',w[4]=='K'and w[0]=='R'),('k',b[4]=='k'and b[7]=='r'),('q',b[4]=='k'and b[0]=='r')]if t)or '-'
def push(group,r,source):
 key=r['network_symmetry_sha256'];prio=int.from_bytes(hashlib.sha256(f'{seed}:{group}:{key}:{r["game_id"]}'.encode()).digest()[:8],'big')
 e=(-prio,key,source,r)
 if len(pools[group])<6000:heapq.heappush(pools[group],e)
 elif e[:3]>pools[group][0][:3]:heapq.heapreplace(pools[group],e)
for j in jobs:
 name=j['name'];f=S/name/'retained.jsonl';g=S/name/'games-complete.jsonl'
 assert sha(f)==j['retained_sha256']==a['shards'][name]['rows_sha256'] and g.exists()
 sources[name]={'rows_sha256':sha(f),'complete_games_sha256':sha(g)}
 for l in f.open():
  r=json.loads(l);counts['scanned']+=1
  if r['split']!='train_candidate':counts['nontrain_candidate']+=1;continue
  key=r['network_symmetry_sha256'];gid=r['game_id']
  if key in prev_keys or gid in prev_games:counts['previous_technical']+=1;continue
  k=np.uint64(int.from_bytes(bytes.fromhex(key)[:8],'little'));i=np.searchsorted(union,k)
  if i<len(union)and union[i]==k:counts['known_exclusion']+=1;continue
  board,stm,cas,ep,hm,full=r['fen'].split();hm=int(hm);guess=rights(board)
  if ep!='-':push('ep',r,name)
  if cas!=guess:push('castle',r,name)
  if ep=='-'and cas==guess:
   if hm>=50:push('halfmove50',r,name)
   elif hm==0:push('zero_clock',r,name)
   else:
    push('ordinary',r,name)
    if hm>=8:push('repeat_pool',r,name)
 print('scanned',name,counts['scanned'],flush=True)
cache={};used_game=set();used_key=set();chosen=[];nondiagnostic=collections.Counter()
def replay(r,source):
 if source not in cache:
  g=S/source/'games-complete.jsonl';cache[source]={f'GEN17-SELF-NNUE-{x["seed"]}':x for x in map(json.loads,g.open())}
 x=cache[source].get(r['game_id'])
 if not x or len(x['moves'])<r['ply']:raise ValueError('missing full game')
 b=chess.Board();hist=x['moves'][:r['ply']]
 for u in hist:
  move=chess.Move.from_uci(u)
  if move not in b.legal_moves:raise ValueError('illegal prefix')
  b.push(move)
 true=b.fen(en_passant='fen')
 if r['fen'] not in (true,b.fen()):raise ValueError('retained state differs from replay')
 recon=chess.Board(None);recon.set_piece_map(b.piece_map());recon.turn=b.turn;recon.castling_rights=chess.BB_CORNERS;recon.castling_rights=recon.clean_castling_rights()
 assert b.is_valid() and recon.is_valid()
 fl=dict(castle_mismatch=b.castling_rights!=recon.castling_rights,ep_legal=b.has_legal_en_passant(),true_halfmove=b.halfmove_clock,repetition2=b.is_repetition(2),repetition3=b.is_repetition(3),legal_set_changed={x.uci()for x in b.legal_moves}!={x.uci()for x in recon.legal_moves},raw_ep_normalized=(r['fen']!=true))
 if b.is_game_over(claim_draw=False):raise ValueError('terminal true position')
 if not any(recon.legal_moves):raise ValueError('terminal reconstructed position')
 return true,recon.fen(),hist,fl
spec=[('ep','ep',48),('castle','castle',48),('halfmove50','halfmove50',48),('repetition','repeat_pool',48),('zero_clock','zero_clock',48),('ordinary','ordinary',48)]
for name,group,limit in spec:
 n=0
 for _,key,source,r in sorted(pools[group],reverse=True):
  if key in used_key or r['game_id'] in used_game:continue
  try:true,recon,hist,fl=replay(r,source)
  except ValueError as e:nondiagnostic[str(e)]+=1;continue
  if name=='ep' and not fl['ep_legal']:continue
  if name=='castle' and (not fl['castle_mismatch']or fl['ep_legal']):continue
  if name=='repetition' and not fl['repetition2']:continue
  if name=='ordinary'and fl['repetition2']:continue
  if name=='zero_clock' and (fl['repetition2']or fl['castle_mismatch']or fl['ep_legal']):continue
  used_game.add(r['game_id']);used_key.add(key);n+=1
  chosen.append(dict(id=len(chosen),group=name,game_id=r['game_id'],network_symmetry_sha256=key,source_shard=source,source_row_fen=r['fen'],true_fen=true,reconstructed_fen=recon,history_moves=hist,ply=r['ply'],flags=fl,phase=r['phase'],split='TECHNICAL_QUARANTINE_NO_TRAIN'))
  if n==limit:break
 counts['selected_'+name]=n
 print('selected',name,n,flush=True)
assert len(chosen)==len(used_key)==len(used_game)
(P/'FROZEN.jsonl').write_text(''.join(json.dumps(r,separators=(',',':'))+'\n'for r in chosen))
(P/'PANEL.tsv').write_text(''.join(f"{r['id']}\t{r['true_fen']}\t{r['reconstructed_fen']}\t{' '.join(r['history_moves'])}\n"for r in chosen))
report=dict(scope='own complete game history technical replacement pilot; stress strata not prevalence; no actual training or permission',training_authorized=False,seed=seed,selection_counts=dict(counts),excluded_prior_technical_receipts=prev_receipts,known_exclusion_lists=lists,known_union_count=len(union),missing_exclusions=['latest Claude actual full path replay','Kaggle external600/prior15 combined actual receipt','8 local sealed holdouts','global cross-cloud join'],sources=sources,skipped_replay=dict(nondiagnostic),unique_games=len(used_game),unique_symmetry_keys=len(used_key),frozen_sha256=sha(P/'FROZEN.jsonl'),panel_sha256=sha(P/'PANEL.tsv'))
(P/'SELECTION.json').write_text(json.dumps(report,indent=2)+'\n')
print(report['selection_counts'],flush=True)
