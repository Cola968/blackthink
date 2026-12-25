"""Read-only freeze true-vs-true network-identical state pairs from actual complete games.
Technical aliasing diagnostic only, never training data or held-out claim."""
from pathlib import Path
import numpy as np,chess,collections,json,hashlib,sys
P=Path('.').resolve();B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest,key
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
prior=json.load((P.parent/'state-replacement-small/SELECTION.json').open())
lists=prior['known_exclusion_lists']
for f,h in lists.items():assert sha(B/f)==h
union=np.unique(np.concatenate([np.fromfile(B/f,'<u8')for f in lists]))
prev_keys=set();prev_games=set();prev_receipts=dict(prior['prior_technical_receipts'])
prev_receipts['day25-expansion/state-replacement-small/FROZEN.jsonl']='eba42b5248de73044436a2c98ca3732a5ba218826989e0b19e5a760c8af0767b'
for f,h in prev_receipts.items():
 assert sha(B/f)==h
 for l in (B/f).open():
  r=json.loads(l);prev_keys.add(r['network_symmetry_sha256']);prev_games.add(r['game_id'])
m=json.load(M.open());a=json.load(A.open());jobs=[j for j in m['shards']if j['name']in a['shards'] and j['name']not in prior['source_hashes']]
jobs=[jobs[i*(len(jobs)-1)//15]for i in range(16)];assert len({j['name']for j in jobs})==16
sources={};pool=collections.defaultdict(list);counts=collections.Counter();seed=202612251738
def fast(b):return (b.pawns,b.knights,b.bishops,b.rooks,b.queens,b.kings,b.occupied_co[0],b.occupied_co[1],b.turn)
for j in jobs:
 name=j['name'];g=S/name/'games-complete.jsonl';f=S/name/'retained.jsonl';r=S/name/'REPORT.json';q=a['shards'][name]
 assert sha(r)==q['report_sha256'] and sha(f)==q['rows_sha256'];rep=json.load(r.open());h=sha(g);assert h==rep['files']['games-complete.jsonl']
 sources[name]=dict(report_sha256=q['report_sha256'],games_complete_sha256=h,rows_sha256=q['rows_sha256'])
 for l in g.open():
  x=json.loads(l);gid=f'GEN17-SELF-NNUE-{x["seed"]}'
  if gid in prev_games:counts['prior_games']+=1;continue
  counts['games_scanned']+=1;board=chess.Board();seen={};moves=x['moves'];pairs=[]
  for ply,u in enumerate(moves):
   k=fast(board)
   if k in seen and board.halfmove_clock<100 and not board.is_repetition(3):
    prev=seen[k]
    state=board.fen(en_passant='fen')
    if prev['fen']!=state and ply>=8:
     can=digest(board)
     if can not in prev_keys:
      v=np.uint64(int.from_bytes(bytes.fromhex(can)[:8],'little'));i=np.searchsorted(union,v)
      if not(i<len(union)and union[i]==v):
       b0=chess.Board(prev['fen']);assert key(b0)==key(board)and digest(b0)==can
       group='castle'if prev['rights']!=board.castling_rights else 'ep'if prev['legal_ep']!=board.has_legal_en_passant() else 'reversible'
       pr=hashlib.sha256(f'{seed}:{group}:{gid}:{can}:{prev["ply"]}:{ply}'.encode()).digest()
       pairs.append((pr,dict(group=group,game_id=gid,source_shard=name,network_symmetry_sha256=can,earlier_fen=prev['fen'],later_fen=state,earlier_ply=prev['ply'],later_ply=ply,history_moves=moves[:ply],earlier_halfmove=prev['halfmove'],later_halfmove=board.halfmove_clock,earlier_repetition2=prev['rep2'],later_repetition2=board.is_repetition(2),rights_changed=prev['rights']!=board.castling_rights,legal_ep_changed=prev['legal_ep']!=board.has_legal_en_passant())))
   if k not in seen:
    seen[k]=dict(ply=ply,fen=board.fen(en_passant='fen'),rights=board.castling_rights,legal_ep=board.has_legal_en_passant(),halfmove=board.halfmove_clock,rep2=False)
   mv=chess.Move.from_uci(u);assert mv in board.legal_moves;board.push(mv);counts['legal_played_plies']+=1
  # Only after entire game legal replay, enter candidates.
  for pr,r in pairs:pool[r['group']].append((pr,r));counts['candidate_'+r['group']]+=1
 print(name,counts['games_scanned'],flush=True)
chosen=[];used_games=set();used_keys=set()
for group,limit in [('castle',32),('ep',24),('reversible',64)]:
 n=0
 for _,r in sorted(pool[group],key=lambda t:t[0]):
  if r['game_id']in used_games or r['network_symmetry_sha256']in used_keys:continue
  used_games.add(r['game_id']);used_keys.add(r['network_symmetry_sha256']);n+=1
  r['id']=len(chosen);chosen.append(r)
  if n==limit:break
 counts['selected_'+group]=n
assert len(chosen)==len(used_games)==len(used_keys) and len(chosen)>0
(P/'FROZEN.jsonl').write_text(''.join(json.dumps(r,separators=(',',':'))+'\n'for r in chosen))
(P/'PANEL.tsv').write_text(''.join(f"{r['id']}\t{r['earlier_fen']}\t{r['later_fen']}\t{' '.join(r['history_moves'][:r['earlier_ply']])}\t{' '.join(r['history_moves'])}\n"for r in chosen))
report=dict(scope='true-vs-true same network-visible exact board/STM state; technical enriched repeat/rights/EP cases, not population or training',training_authorized=False,seed=seed,counts=dict(counts),prior_technical_receipts=prev_receipts,source_hashes=sources,known_exclusion_lists=lists,known_union_count=len(union),missing_exclusions=prior['missing_exclusions'],frozen_sha256=sha(P/'FROZEN.jsonl'),panel_sha256=sha(P/'PANEL.tsv'),unique_games=len(used_games),unique_canonical_pairs=len(used_keys))
(P/'SELECTION.json').write_text(json.dumps(report,indent=2)+'\n');print(counts,flush=True)
