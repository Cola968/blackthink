"""EVAL/data-integrity audit of original production only; no training material modified.
Uniform sample 500 full terminal games per 10k/20k stratum from 67,340 receipt-backed games.
"""
import bisect,collections,hashlib,json,random,pathlib,time,math
import chess,numpy as np
from verify_night_selfplay import sha,REC,packed,phase
r=pathlib.Path(__file__).parent.resolve()
runs=r.parent.parent/'night/handover-g3/runs'
scopes=[(runs/'scout-verified',runs)]+[(s/'verified',s) for s in sorted(runs.glob('wave-*')) if int(s.name.split('-')[-1])<=151 and (s/'verified/verified.json').exists()]
sources={10000:[],20000:[]}
for v,w in scopes:
 rec=json.loads((v/'verified.json').read_text());assert rec['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'
 for a in rec['workers']:
  p=w/a['path'];q=p/'receipt.json';assert sha(q)==a['receipt_sha256']
  wr=json.loads(q.read_text());assert wr['budget']==a['budget'] and wr['terminal_games']==a['terminal_games']
  sources[a['budget']].append((p/'games.jsonl',a['terminal_games'],wr['ledger_sha256'],v))
seed=202612300938
rng=random.Random(seed);population={b:sum(x[1] for x in ss) for b,ss in sources.items()};assert population=={10000:43228,20000:24112}
selected={};used_scopes=set();manifest=[]
for budget,ss in sources.items():
 rank=sorted(rng.sample(range(population[budget]),500));offset=0
 for p,n,h,v in ss:
  a=bisect.bisect_left(rank,offset);z=bisect.bisect_left(rank,offset+n)
  if z>a:
   local={i-offset for i in rank[a:z]};assert sha(p)==h
   count=0
   for idx,l in enumerate(p.open()):
    if idx in local:
     g=json.loads(l);assert g['budget']==budget and g['game_id'] not in selected
     selected[g['game_id']]=g;manifest.append({'budget':budget,'gid':g['game_id'],'seed':g['seed'],'source':str(p.relative_to(runs)),'source_sha':h,'line_index':idx,'scope':str(v.relative_to(runs))});used_scopes.add(v)
    count+=1
   assert count==n
  offset+=n
assert len(selected)==1000
mf={'scope':'DATA_INTEGRITY_EVAL_ONLY','sample_rng':seed,'population':population,'selected':manifest,'code_sha':sha(__file__)}
(r/'sample-manifest.json').write_text(json.dumps(mf,indent=2,sort_keys=True)+'\n')
# Exact retained original records for sampled games; read only verified BTD from scopes.
admitted=collections.defaultdict(collections.Counter)
dtype=np.dtype([('occ','<u8'),('pieces','S16'),('cp','<i2'),('wdl','u1'),('stm','u1'),('gid','<u4')]);assert dtype.itemsize==REC.size
ids=np.array(list(selected),dtype=np.uint32)
for v in used_scopes:
 rec=json.loads((v/'verified.json').read_text())
 for n,f in rec['files'].items():
  p=v/n;assert sha(p)==f['sha256'];arr=np.fromfile(p,dtype=dtype);assert len(arr)==f['rows']
  hit=arr[np.isin(arr['gid'],ids)]
  for row in hit:admitted[int(row['gid'])][row.tobytes()]+=1
print('FROZEN',len(selected),'scopes',len(used_scopes),'admitted',sum(sum(c.values()) for c in admitted.values()),flush=True)
def claim(b,rep,dup):
 # Exact python-chess transposition key incorporates legal ep rights and castling.
 now=rep[b._transposition_key()]>=3;three_by=False
 if not now and dup:
  for m in b.generate_legal_moves():
   if b.is_irreversible(m):continue
   b.push(m);ok=rep[b._transposition_key()]>=2;b.pop()
   if ok:three_by=True;break
 fifty_now=b.is_fifty_moves();fifty_by=False
 if not fifty_now and b.halfmove_clock>=99:fifty_by=b.can_claim_fifty_moves()
 # Cross-check every positive with library; negatives cross-check deterministic sample.
 if now or three_by:assert b.can_claim_threefold_repetition()
 return {'three_now':now,'three_by':three_by,'fifty_now':fifty_now,'fifty_by':fifty_by}
stats=collections.defaultdict(collections.Counter);games=[];begin=time.monotonic()
for idx,g in enumerate(selected.values()):
 b=chess.Board();rep=collections.Counter({b._transposition_key():1});dup=False
 budget=g['budget'];z=stats[budget];z['games']+=1
 result=g['result'];winner=None if result=='1/2-1/2' else (result=='1-0')
 z['decisive_games']+=winner is not None
 first_any=None;first_loser=None;first_by={};selected_rows=[];claim_count=0;bad_claim_prefix=False
 for ply,x in enumerate(g['prefix']+g['search']):
  prefix=ply<len(g['prefix']);m=b.parse_uci(x if prefix else x['uci']);assert m in b.legal_moves
  assert not b.is_game_over(claim_draw=False)
  c=claim(b,rep,dup)
  if (idx*997+ply)%2048==0:assert (c['three_now'] or c['three_by'])==b.can_claim_threefold_repetition() and (c['fifty_now'] or c['fifty_by'])==b.can_claim_fifty_moves()
  if any(c.values()):
   claim_count+=1
   ev={'ply':ply,'side':'W' if b.turn else 'B','prefix':prefix,'halfmove':b.halfmove_clock,'kind':[k for k,y in c.items() if y]}
   if first_any is None:first_any=ev
   if winner is not None and b.turn!=winner and first_loser is None:first_loser=ev
   for k,v in c.items():
    if v and k not in first_by:first_by[k]=ev
  if not prefix and x['sel']:
   k=packed(b);wdl=1 if winner is None else 2 if winner==b.turn else 0
   raw=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],x['cp'],wdl,k[24],g['game_id'])
   hit=admitted[g['game_id']][raw]>0
   if hit:admitted[g['game_id']][raw]-=1
   selected_rows.append((ply,hit,wdl,phase(b)))
  irreversible=b.is_irreversible(m);b.push(m)
  if irreversible:rep=collections.Counter();dup=False
  k=b._transposition_key();rep[k]+=1;dup|=rep[k]>=2
 o=b.outcome(claim_draw=False);assert o is not None and o.result()==result
 assert not any(admitted[g['game_id']].values()),'BTD retained record lacks sampled ledger occurrence'
 z['plies']+=len(g['prefix'])+len(g['search']);z['selected_candidates']+=len(selected_rows);z['admitted']+=sum(x[1] for x in selected_rows);z['claimable_games']+=first_any is not None
 for k in first_by:z['games_'+k]+=1
 for label,ev in [('first_any',first_any),('first_loser',first_loser)]:
  if ev is None or winner is None:continue
  z[label+'_decisive_games']+=1;z[label+'_prefix_games']+=ev['prefix'];z[label+'_claimant_eventual_loser']+=(ev['side']==('B' if winner else 'W'))
  for ply,hit,wdl,ph in selected_rows:
   # All earlier rows experience counterfactual WDL draw; later rows would not exist.
   stage='before' if ply<ev['ply'] else 'at_or_after';z[label+'_selected_'+stage]+=1;z[label+'_admitted_'+stage]+=hit
   if hit:z[label+'_admitted_'+stage+'_'+('win' if wdl==2 else 'loss')]+=1
 games.append({'gid':g['game_id'],'budget':budget,'actual_result':result,'claim_count':claim_count,'first_any':first_any,'first_loser':first_loser,'first_by':first_by,'selected':len(selected_rows),'admitted':sum(x[1] for x in selected_rows),'admitted_before_first_loser':sum(x[1] and first_loser is not None and x[0]<first_loser['ply'] for x in selected_rows),'admitted_at_or_after_first_loser':sum(x[1] and first_loser is not None and x[0]>=first_loser['ply'] for x in selected_rows)})
(r/'games-audit.jsonl').write_text(''.join(json.dumps(g,separators=(',',':'))+'\n' for g in games))
def wilson(x,n):
 p=x/n;z=1.959963984540054;den=1+z*z/n;c=(p+z*z/(2*n))/den;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return [max(0,c-h),min(1,c+h)]
report={'scope':'DATA_INTEGRITY_EVAL_ONLY','status':'COMPLETE','population':population,'sample_manifest_sha':sha(r/'sample-manifest.json'),'games_audit_sha':sha(r/'games-audit.jsonl'),'elapsed_replay_s':time.monotonic()-begin,'by_budget':{str(k):dict(v) for k,v in stats.items()},'intervals':{str(k):{label:wilson(v[label],500) for label in ['claimable_games','first_any_decisive_games','first_loser_decisive_games']} for k,v in stats.items()},'limitations':'Legal claims are optional under standard chess; actual no-claim terminal WDL is valid for that policy. Ex-post eventual loser ability is a conservative counterfactual, not a proof of rational intention or optimal play. Earlier rows would be draw WDL, later rows would not exist under claim; no score changes asserted. Original 1000-game stratified population sample, game-level interval, correlated positions not IID. Exact admitted original records before later UHO/EVAL exclusions. Threefold claims use full prefix+history, irreversible reset; all positives and deterministic subset checked against python-chess.'}
(r/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2),flush=True)
