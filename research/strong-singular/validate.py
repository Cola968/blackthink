import pathlib,sys,csv,hashlib,random,statistics,json,collections,math,gzip,chess,chess.pgn,numpy as np
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();plan=(P/'openings.tsv').read_text().splitlines();assert len(plan)==64 and sha(P/'openings.tsv')=='c2d1a5157135477be06489c1503d29735ddab6952dca413bcc71bb5365de5ffc';
assert 'MATCH CHILDREN ALL EXIT 0' in (P/'run.log').read_text();assert len(json.loads((P/'parity.json').read_text()))==16
pairs=collections.defaultdict(list);counts=collections.Counter();terms=collections.Counter();all_keys=set();seen=set();games=[];moves=0;nodes=[0,0];arm_moves=[0,0];overs=[0,0];maxover=[0,0];uses=[0,0];raw={}
for worker in range(3):
 gp=P/f'worker-{worker}.games.tsv';mp=P/f'worker-{worker}.moves.tsv';raw[gp.name]=sha(gp);raw[mp.name]=sha(mp);by=collections.defaultdict(list)
 for r in csv.DictReader(mp.open(),delimiter='\t'):by[(int(r['pair']),int(r['candidate_color']))].append(r)
 for g in csv.DictReader(gp.open(),delimiter='\t'):
  pair=int(g['pair']);c=0 if g['candidate_color']=='white' else 1;assert pair%3==worker and (pair,c) not in seen;seen.add((pair,c));fen,op=plan[pair].split('\t');assert (g['opening'],g['opening_fen'])==(op,fen);b=chess.Board();game=chess.pgn.Game();pn=game
  def mark():all_keys.add(int.from_bytes(bytes.fromhex(digest(b))[:8],'little'))
  mark()
  for u in op.split():m=chess.Move.from_uci(u);assert m in b.legal_moves;pn=pn.add_variation(m);b.push(m);mark()
  assert b.fen(en_passant='fen')==fen;rs=by.pop((pair,c));assert len(rs)==int(g['plies']);gsums=[0,0]
  for i,r in enumerate(rs):
   assert int(r['ply'])==i and r['fen']==b.fen(en_passant='fen');cand=int(r['candidate']);assert bool(cand)==(b.turn==(c==0));n=int(r['nodes']);assert n>0 and int(r['depth'])>0
   nodes[cand]+=n;gsums[cand]+=n;arm_moves[cand]+=1;overs[cand]+=int(n>30000);maxover[cand]=max(maxover[cand],n-30000);m=chess.Move.from_uci(r['move']);assert m in b.legal_moves;pn=pn.add_variation(m);b.push(m);mark();moves+=1
  assert gsums==[int(g['control_nodes']),int(g['candidate_nodes'])];term=g['termination'];result=g['result_candidate'];terms[term]+=1;counts[result]+=1
  if term=='mate':assert b.is_checkmate() and result==('0' if b.turn==(c==0) else '1')
  elif term=='stalemate':assert b.is_stalemate() and result=='0.5'
  elif term=='insufficient':assert b.is_insufficient_material() and result=='0.5'
  elif term=='50move':assert b.is_fifty_moves() and result=='0.5'
  elif term=='threefold':assert b.is_repetition(3) and result=='0.5'
  elif term=='cap':assert len(rs)==300 and result=='*' and not b.is_game_over()
  else:raise ValueError(term)
  assert int(g['control_uses1'])==int(g['control_uses2'])==0;uses[0]+=int(g['candidate_uses1']);uses[1]+=int(g['candidate_uses2']);pairs[pair].append(result)
  game.headers['Event']='StrongSingular research screen';game.headers['Round']=f'{pair+1}.{c+1}';game.headers['White']='StrongSingular ON' if c==0 else 'StrongSingular OFF';game.headers['Black']='StrongSingular OFF' if c==0 else 'StrongSingular ON';game.headers['Result']='*' if result=='*' else '1/2-1/2' if result=='0.5' else ('1-0' if (result=='1')==(c==0) else '0-1');game.headers['Termination']=term;games.append((pair,c,str(game)))
 assert not by
assert len(seen)==128 and len(pairs)==64 and all(len(v)==2 for v in pairs.values()) and uses[1]==0
lo=[sum(float(x) if x!='*' else 0 for x in pairs[i])/2 for i in range(64)];hi=[sum(float(x) if x!='*' else 1 for x in pairs[i])/2 for i in range(64)];mid=[(x+y)/2 for x,y in zip(lo,hi)];rng=random.Random(202612251429);inds=[rng.choices(range(64),k=64) for _ in range(20000)];low=sorted(statistics.mean(lo[i] for i in a) for a in inds)[499];high=sorted(statistics.mean(hi[i] for i in a) for a in inds)[19499]
def elo(s):return 400*math.log10(s/(1-s)) if 0<s<1 else None
pg=P/'games.pgn';pg.write_text('\n\n'.join(g for _,_,g in sorted(games))+'\n');dg=P/'played-paths.u64';np.sort(np.array(list(all_keys),dtype='<u8')).tofile(dg)
report={'job_id':'StrongSingular','scope':'one fixed-node research screen, no time control confirmation; no Champion','status':'COMPLETE','pairs':64,'games':128,'wdlc':dict(counts),'termination':dict(terms),'independent_legal_moves':moves,'actual_nodes_control_candidate':nodes,'moves_control_candidate':arm_moves,'overrun_counts_control_candidate':overs,'max_overrun_control_candidate':maxover,'strong_singular_extra_extensions_and_path_leak':uses,'censor_score_bounds':[statistics.mean(lo),statistics.mean(hi)],'paired_bootstrap95_conservative_score':[low,high],'paired_elo_equivalent_mid_and_conservative_interval':[elo(statistics.mean(mid)),elo(low),elo(high)],'training_authorized':False,'adopt':False,'raw_sha256':raw,'pgn_sha256':sha(pg),'played_path_digest_count':len(all_keys),'played_path_digest_sha256':sha(dg),'driver_sha256':sha(P/'build/paired'),'binary_sha256':sha(P/'build/blackthink'),'opening_sha256':sha(P/'openings.tsv'),'proof_parity_sha256':sha(P/'parity.json')}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print(json.dumps(report,indent=2))
