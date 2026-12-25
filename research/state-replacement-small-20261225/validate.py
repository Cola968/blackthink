from pathlib import Path
import chess,csv,json,statistics,collections,hashlib,numpy as np,sys
P=Path('.').resolve();B=P.parents[1];sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
selection=json.load((P/'SELECTION.json').open());assert sha(P/'FROZEN.jsonl')==selection['frozen_sha256']
rows=[json.loads(l)for l in P.joinpath('FROZEN.jsonl').open()]
raw={}
for i in range(6):
 f=P/f'worker{i}'/'RAW.tsv'
 for z in csv.DictReader(f.open(),delimiter='\t'):
  k=(int(z['id']),int(z['arm']));assert k not in raw;raw[k]=z
assert len(raw)==2*len(rows)
game=set();sym=set();counts=collections.Counter();details=[];subsets=collections.defaultdict(list);eligible=collections.defaultdict(list);out=P.joinpath('TRUE20K-QUARANTINE.jsonl')
with out.open('w')as stream:
 for i,r in enumerate(rows):
  assert r['id']==i and r['game_id'] not in game and r['network_symmetry_sha256']not in sym
  game.add(r['game_id']);sym.add(r['network_symmetry_sha256']);a=[raw[i,0],raw[i,2]]
  b=chess.Board()
  for u in r['history_moves']:m=chess.Move.from_uci(u);assert m in b.legal_moves;b.push(m)
  assert b.fen(en_passant='fen')==r['true_fen']and digest(b)==r['network_symmetry_sha256']
  q=chess.Board(r['reconstructed_fen']);legal=[{m.uci()for m in x.legal_moves}for x in (b,q)]
  for j,z in enumerate(a):assert set(z['legal_moves'].split(','))==legal[j] and z['bestmove']in legal[j] and 0<int(z['nodes'])<=20000 and int(z['fresh_tt_mb'])==2
  cp=[int(x['score'])for x in a];nodes=[int(x['nodes'])for x in a];moves=[x['bestmove']for x in a];exact=all(n==20000 for n in nodes);mate=any(abs(x)>=31872 for x in cp)
  z=dict(id=i,original_split=r['original_split'],phase=r['phase'],stm=r['stm'],flags=r['flags'],cp=cp,nodes=nodes,moves=moves,all_exact=exact,mate=mate,legal_set_changed=legal[0]!=legal[1],recon_best_illegal_true=moves[1]not in legal[0],true_best_illegal_recon=moves[0]not in legal[1])
  details.append(z);groups=['all',r['original_split'],r['phase'],r['stm']]
  for f in ('castle_mismatch','ep_legal','repetition2','legal_set_changed'):
   if r['flags'][f]:groups.append(f)
  if r['flags']['true_halfmove']>=50:groups.append('halfmove50')
  for group in groups:subsets[group].append(z)
  counts['raw_'+r['original_split']]+=1
  if exact and not mate:
   e=dict(r,teacher_cp_stm_true=cp[0],teacher_bestmove_true=moves[0],actual_nodes_true=nodes[0],wdl_unknown=True,training_authorized=False,diagnostic_quarantine=True)
   stream.write(json.dumps(e,separators=(',',':'))+'\n');eligible[r['original_split']].append((i,r['game_id'],r['network_symmetry_sha256']))
   counts['matched_exact_nonmate_'+r['original_split']]+=1
  elif mate:counts['matched_excluded_mate']+=1
  else:counts['matched_excluded_early_stop']+=1
assert len(game)==len(sym)==len(rows)
assert not {x[1]for x in eligible['train_candidate']}&{x[1]for x in eligible['devval']} and not {x[2]for x in eligible['train_candidate']}&{x[2]for x in eligible['devval']}
def summary(a):
 m=[z for z in a if z['all_exact']and not z['mate']];delta=np.array([z['cp'][1]-z['cp'][0]for z in m])
 r=dict(rows=len(a),actual_nodes=sum(sum(z['nodes'])for z in a),exact_nonmate_pairs=len(m),both_exact=sum(z['all_exact']for z in a),bestmove_changed=sum(z['moves'][0]!=z['moves'][1]for z in a),legal_set_changed=sum(z['legal_set_changed']for z in a),recon_best_illegal_true=sum(z['recon_best_illegal_true']for z in a),true_best_illegal_recon=sum(z['true_best_illegal_recon']for z in a))
 if len(m):r.update(cp_mae=float(np.mean(abs(delta))),mean_signed_cp=float(np.mean(delta)),max_abs_cp=int(max(abs(delta))),abs_ge100=int((abs(delta)>=100).sum()))
 return r
report=dict(scope='bounded own true-state paired technical replacement candidate, original split retained, no training or new transfer, known-only exclusion; no actual normbig identity',training_authorized=False,release_approved=False,selection=selection,counts=dict(counts),paired_searches=len(raw),actual_nodes=sum(sum(x['nodes'])for x in details),groups={k:summary(v)for k,v in subsets.items()},retained_unique_games=sum(len(v)for v in eligible.values()),retained_game_overlap=0,retained_symmetry_overlap=0,all_canonical_recomputed_exact=len(rows),true_quarantine_sha256=sha(out),frozen_sha256=sha(P/'FROZEN.jsonl'),worker_raw_sha256={str(i):sha(P/f'worker{i}'/'RAW.tsv')for i in range(6)})
P.joinpath('DETAILS.jsonl').write_text(''.join(json.dumps(z,separators=(',',':'))+'\n'for z in details))
P.joinpath('REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
print(report['counts'],report['groups']['all'],flush=True)
