"""Small true-state replacement corpus candidate, quarantine only, no training or new transfer."""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,sys
P=Path('.').resolve();B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
prior=json.load((P.parent/'state-history-pilot/SELECTION.json').open())
lists=prior['known_exclusion_lists']
for f,h in lists.items():assert sha(B/f)==h
union=np.unique(np.concatenate([np.fromfile(B/f,'<u8')for f in lists]))
prev_keys=set();prev_games=set();prev_receipts=dict(prior['excluded_prior_technical_receipts'])
prev_receipts['day25-expansion/state-history-pilot/FROZEN.jsonl']='3b9e3564b2bfd103cda67b2aa3d2b31b04bffba56344541fb0f2dcb330900e21'
for f,h in prev_receipts.items():
 assert sha(B/f)==h
 for l in (B/f).open():
  r=json.loads(l);prev_keys.add(r['network_symmetry_sha256']);prev_games.add(r['game_id'])
m=json.load(M.open());a=json.load(A.open());jobs=[j for j in m['shards']if j['name']in a['shards']];assert len(jobs)==411
jobs=[jobs[i*(len(jobs)-1)//63]for i in range(64)];assert len({j['name']for j in jobs})==64
# One candidate per game per stratum. Fixed phase/colour quotas. Never use score/teacher best in selection.
quota={}
for split,counts in [('train_candidate',{'endgame':1024,'opening':1024,'middlegame':2048}),('devval',{'endgame':128,'opening':128,'middlegame':256})]:
 for phase,n in counts.items():
  for stm in ('white','black'):quota[split,phase,stm]=n
pool={g:{}for g in quota};game_split={};sources={};counts=collections.Counter();seed=202612251722
for j in jobs:
 name=j['name'];f=S/name/'retained.jsonl';g=S/name/'games-complete.jsonl';rep=S/name/'REPORT.json'
 z=a['shards'][name];assert sha(f)==j['retained_sha256']==z['rows_sha256'] and sha(rep)==z['report_sha256']
 rr=json.load(rep.open());gsha=sha(g);assert rr['files']['games-complete.jsonl']==gsha and rr['files']['retained.jsonl']==j['retained_sha256']
 sources[name]=dict(report_sha256=z['report_sha256'],rows_sha256=j['retained_sha256'],complete_games_sha256=gsha)
 for l in f.open():
  r=json.loads(l);counts['scanned']+=1;gid=r['game_id'];key=r['network_symmetry_sha256'];sp=r['split']
  if gid in game_split:assert game_split[gid]==sp
  else:game_split[gid]=sp
  st=(sp,r['phase'],r['stm'])
  if st not in quota:counts['wrong_split_or_phase']+=1;continue
  if gid in prev_games or key in prev_keys:counts['prior_technical']+=1;continue
  k=np.uint64(int.from_bytes(bytes.fromhex(key)[:8],'little'));i=np.searchsorted(union,k)
  if i<len(union)and union[i]==k:counts['known_exclusion']+=1;continue
  pr=hashlib.sha256(f'{seed}:{st}:{gid}:{key}'.encode()).digest()
  old=pool[st].get(gid)
  if old is None or pr<old[0]:pool[st][gid]=(pr,name,r)
 print('scanned',name,counts['scanned'],flush=True)
cache={};used_game=set();used_key=set();chosen=[];skips=collections.Counter();quota_result={}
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
 if digest(b)!=r['network_symmetry_sha256']:raise ValueError('canonical digest mismatch')
 recon=chess.Board(None);recon.set_piece_map(b.piece_map());recon.turn=b.turn;recon.castling_rights=chess.BB_CORNERS;recon.castling_rights=recon.clean_castling_rights()
 assert b.is_valid()and recon.is_valid()
 fl=dict(castle_mismatch=b.castling_rights!=recon.castling_rights,ep_legal=b.has_legal_en_passant(),true_halfmove=b.halfmove_clock,repetition2=b.is_repetition(2),repetition3=b.is_repetition(3),legal_set_changed={m.uci()for m in b.legal_moves}!={m.uci()for m in recon.legal_moves},raw_ep_normalized=(r['fen']!=true))
 if b.is_game_over(claim_draw=False)or b.is_repetition(3)or not any(recon.legal_moves):raise ValueError('terminal/3fold selected')
 return true,recon.fen(),hist,fl
# Validate exclusive source train/dev game membership, prioritize rarer groups before middlegame.
for st,n in quota.items():
 c=0
 for _,source,r in sorted(pool[st].values(),key=lambda x:x[0]):
  key=r['network_symmetry_sha256'];gid=r['game_id']
  if gid in used_game or key in used_key:continue
  try:t,q,h,fl=replay(r,source)
  except ValueError as e:skips[str(e)]+=1;continue
  used_game.add(gid);used_key.add(key);c+=1
  chosen.append(dict(id=len(chosen),original_split=st[0],phase=st[1],stm=st[2],game_id=gid,network_symmetry_sha256=key,source_shard=source,source_row_fen=r['fen'],true_fen=t,reconstructed_fen=q,history_moves=h,ply=r['ply'],flags=fl,split='QUARANTINE_NO_TRAIN'))
  if c==n:break
 quota_result['/'.join(st)]={'requested':n,'selected':c,'pool_unique_games':len(pool[st])}
 print('selected',st,c,'/',n,flush=True)
assert len(chosen)==len(used_key)==len(used_game)
(P/'FROZEN.jsonl').write_text(''.join(json.dumps(r,separators=(',',':'))+'\n'for r in chosen))
# Round-robin deterministic worker slices; global frozen order is unchanged.
for i in range(6):
 sub=P/f'worker{i}';sub.mkdir(exist_ok=True)
 sub.joinpath('PANEL.tsv').write_text(''.join(f"{r['id']}\t{r['true_fen']}\t{r['reconstructed_fen']}\t{' '.join(r['history_moves'])}\n"for r in chosen[i::6]))
receipt=dict(status='QUARANTINE_ONLY',training_authorized=False,seed=seed,scan_counts=dict(counts),quotas=quota_result,selected_rows=len(chosen),game_split_overlap=0,symmetry_overlap=0,all_game_ids_unique=True,all_canonical_ids_unique=True,known_union_count=len(union),known_exclusion_lists=lists,known_exclusion_hits_selected=0,missing_exclusions=prior['missing_exclusions'],prior_technical_receipts=prev_receipts,source_hashes=sources,replay_skips=dict(skips),frozen_sha256=sha(P/'FROZEN.jsonl'),scope='bounded representative phase/color quota technical replacement, original split preserved, no train/pack/transfer')
(P/'SELECTION.json').write_text(json.dumps(receipt,indent=2)+'\n');print('selected total',len(chosen),flush=True)
