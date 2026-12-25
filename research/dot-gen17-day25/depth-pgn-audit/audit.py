"""Independent read-only raw PGN verification: no match replay engine/optimizer, no training."""
from pathlib import Path
import gzip,hashlib,collections,struct,json,math,numpy as np,chess,chess.pgn
P=Path(__file__).resolve().parent; sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest(); pins={n:h for h,n in (line.split() for line in (P/'SHA256SUMS').read_text().splitlines())};assert all(sha(P/n)==h for n,h in pins.items());
def key(b):
 c=[]
 p=b.piece_map()
 for mask,swap in ((0,False),(56,True),(7,False),(63,True)):
  t=sorted((s^mask,p.piece_type-1+6*int((not p.color)^swap)) for s,p in p.items());n=[v for s,v in t]+[0]*(32-len(t));c.append(struct.pack('<Q',sum(1<<s for s,v in t))+bytes(n[i]|n[i+1]<<4 for i in range(0,32,2))+bytes([int((not b.turn)^swap)]))
 return int.from_bytes(hashlib.sha256(min(c)).digest()[:8],'little')
def elo(score):return 400*math.log10(score/(1-score))
rng=np.random.default_rng(202612251015);allkeys=set();allgames=collections.defaultdict(list);summary={};raw_paths=collections.Counter();
for f in sorted(P.glob('*.pgn.gz')):
 groups=collections.defaultdict(dict);terms=collections.Counter();reason=collections.Counter();legality_errors=[];pathkeys=set();w=d=l=0
 with gzip.open(f,'rt',encoding='utf-8') as stream:
  while (g:=chess.pgn.read_game(stream)) is not None:
   assert not g.errors,(f.name,g.errors);hh=g.headers;assert hh['NodeLimit']=='5000' and hh['TimeControl']=='-' and {hh['White'],hh['Black']}=={'candidate','baseline'};pair,col=map(int,hh['Round'].split('.'));assert col in (1,2) and col not in groups[pair];assert (hh['White']=='candidate')==(col==1);b=g.board();moves=tuple(m.uci() for m in g.mainline_moves());assert b.is_valid() and moves;pathkeys.add(key(b));raw_paths[moves]+=1
   for m in moves:b.push_uci(m);pathkeys.add(key(b))
   t=hh['Termination'];res=hh['Result'];terms[t]+=1
   if res=='1/2-1/2':s=.5;d+=1
   elif res in ('1-0','0-1'):
    s=float((res=='1-0')==(hh['White']=='candidate'));w+=int(s==1);l+=int(s==0)
   else:raise AssertionError((f.name,hh))
   if t=='checkmate' and (not b.is_checkmate() or res!=b.result()):reason['checkmate_mismatch']+=1
   elif t=='stalemate' and not b.is_stalemate():reason['stalemate_mismatch']+=1
   elif t=='threefold_repetition' and not b.is_repetition(3):reason['threefold_not_realized']+=1
   elif t=='fifty_move_rule' and not b.is_fifty_moves():reason['fifty_not_realized']+=1
   groups[pair][col]=(s,moves)
 complete=[];incomplete=[];prefix=collections.Counter()
 for pair,g in groups.items():
  if len(g)!=2:incomplete.append(pair);continue
  lcp=0
  for a,b in zip(g[1][1],g[2][1]):
   if a!=b:break
   lcp+=1
  prefix[lcp]+=1;complete.append((pair,(g[1][0]+g[2][0])/2,g[1][1][:min(16,lcp)],lcp))
 arr=np.array([i[1] for i in complete]);assert len(arr)>0;boots=arr[rng.integers(0,len(arr),(10000,len(arr)))].mean(axis=1);inter=np.quantile(boots,[.025,.975]);allkeys.update(pathkeys);stem=f.name.rsplit('-s',1)[0];allgames[stem].append(complete)
 summary[f.name]={'sha256':sha(f),'games':sum(terms.values()),'wdl':[w,d,l],'complete_pairs':len(complete),'incomplete_pair_ids':incomplete,'paired_score':float(arr.mean()),'elo':elo(float(arr.mean())),'bootstrap95_elo':[elo(float(k)) for k in inter],'pair_common_prefix_length':dict(prefix),'termination':dict(terms),'termination_mismatches':dict(reason),'unique_played_positions':len(pathkeys)};print(f.name, summary[f.name]['complete_pairs'],summary[f.name]['elo'],len(pathkeys),flush=True)
combined={}
for name,lists in allgames.items():
 # If seeds reuse same fixed ≥16-ply opening, group those outcomes together for conservative CI.
 pairs=[v for ls in lists for v in ls];arr=np.array([p[1] for p in pairs]);g=collections.defaultdict(list)
 for i,p in enumerate(pairs):g[(p[2] if p[3]>=16 else ('short',i))].append(p[1]);
 # Resample opening clusters, retaining all paired outcomes in each sampled cluster.
 sums=np.array([sum(v) for v in g.values()]);counts=np.array([len(v) for v in g.values()]);indices=rng.integers(0,len(g),(10000,len(g)));boot=sums[indices].sum(axis=1)/counts[indices].sum(axis=1);ci=[elo(float(p)) for p in np.quantile(boot,[.025,.975])];combined[name]={'total_complete_pairs':len(pairs),'opening_clusters_16ply':len(g),'cross_seed_or_repeated_clusters':sum(len(v)>1 for v in g.values()),'short_common_prefix_pairs':sum(p[3]<16 for p in pairs),'score':float(arr.mean()),'elo':elo(float(arr.mean())),'cluster_bootstrap95_elo':ci,'note':'16-ply common prefix inferred from PGNs, not authoritative opening book; conservative cluster grouping if equal.'}
pinned=P.parent/'claude-0932/depth-games.u64';assert sha(pinned)=='759f6b29afdb7736bc5221ad312f23e84faebe10a739d2a964c7d8de9989288b';u=np.fromfile(pinned,'<u8');k=np.array(sorted(allkeys),'<u8');missing=np.setdiff1d(k,u);not_played=np.setdiff1d(u,k);report={'status':'TECHNICAL_READONLY_PGN_AUDIT_NO_TRAIN_OR_CHAMPION_AUTHORIZATION','training_authorized':False,'source_commit':'8776d10f','source_sha256s':pins,'files':summary,'combined':combined,'actual_games':sum(raw_paths.values()),'unique_move_paths':len(raw_paths),'identical_repeated_move_paths':sum(raw_paths.values())-len(raw_paths),'played_union_count':len(k),'played_union_sha256':hashlib.sha256(k.tobytes()).hexdigest(),'depth_digest_count':len(u),'played_position_missing_from_depth_digest':len(missing),'digest_not_observed_in_played_mainlines':len(not_played),'limitations':'No UCI raw logs or PV moves in PGNs, no evidence of exact node count per move, no independent time-control confirmation; no certification of training- or Champion-gate. Cluster interval exploratory for screened candidates.'};(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps({k:v for k,v in report.items() if k!='files'}),flush=True)
