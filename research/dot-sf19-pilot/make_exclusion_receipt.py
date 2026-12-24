#!/usr/bin/env python3
"""Stage300 external matches + 15 exact prior summaries -> conservative digest-only exclusion receipt."""
import argparse,collections,hashlib,json,re
from pathlib import Path
import numpy as np,chess,chess.pgn
import holdout_manifest as hm
import train_scale as scale
import uci_calibrate as uc
need=uc.need;sha=uc.sha;read=uc.read;write=uc.write
HERE=Path(__file__).parent
def check_helpers():
 for f,h in {'holdout_manifest.py':'b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be','train_scale.py':'7599b3f43dc1f51f78958d2e5754e1a2983a21e9254e65fb8edc962c9f5e6ac2','train_night.py':'d2c95ec26e6bbf6acb9932cd254b8b4dbaacfb27aa94a749d41b03e3492b0604','uci_calibrate.py':'9948d7ca2c7ad26d656811fe075d1514b80f9881cdfa18233896a40f217faa3d','opening_keys.py':'367b0951f4a51b54b1028bb0c28da6ae2a82f35ad8b22ecf34a74984c6f829b2','prior-digests.txt':'eb19cfe92a2efa82cc71f836bca8025b6bc65abf1efd72592e6f2d4ca986078e'}.items():need(sha(HERE/f)==h,'exact helper '+f)
 need(chess.__version__=='1.11.2' and hm.VERSION=='bt-canon-1','canonicalizer identity')
class Collector:
 def __init__(self):self.keys=set();self.boards=[];self.sides=[];self.pv_lines=0;self.pv_prefix_moves=0;self.invalid_pv_suffix=0
 def add(self,b):
  c,t=hm.fen_board(b.board_fen(),'w' if b.turn else 'b');self.boards.append(c);self.sides.append(t)
  if len(self.boards)>=8192:self.drain()
 def drain(self):
  if self.boards:self.keys.update(map(int,hm.canon_digests(np.array(self.boards,np.uint8),np.array(self.sides,np.uint8))));self.boards.clear();self.sides.clear()
 def replay(self,moves,b=None):
  b=chess.Board() if b is None else b.copy(stack=True);self.add(b)
  for u in moves:b.push_uci(u);self.add(b)
  return b
 def logs(self,p,expected_moves,side,trace):
  # Each physical engine's ordered position/go commands must correspond to exact game trace.
  roots=[];b=None;active=False;best=[];self.pv_lines+=0
  with p.open() as f:
   for raw in f:
    m=re.fullmatch(r'\d+ ([<>]) (.*)\n?',raw)
    need(m is not None,'malformed UCI log')
    d,l=m.groups()
    if d=='>' and l.startswith('position '):
     need(l.startswith('position startpos moves '),'unexpected position syntax')
     moves=l.split()[3:];need(moves==expected_moves[len(roots)],'position/go mismatch to replayed game')
     b=self.replay(moves);need((0 if b.turn else 1)==side,'side to move');roots.append(moves);active=False
    elif d=='>' and l.startswith('go '):
     need(b is not None and not active,'go without root');active=True
    elif d=='<' and l.startswith('bestmove '):
     need(active and b is not None,'bestmove without search');best.append(l.split()[1]);active=False
    elif d=='<' and l.startswith('info ') and not l.startswith('info string ') and ' pv ' in l and b is not None:
     self.pv_lines+=1;q=b.copy(stack=True);self.add(q)
     for u in l.split(' pv ',1)[1].split():
      try:move=chess.Move.from_uci(u)
      except ValueError:self.invalid_pv_suffix+=1;break
      if move not in q.legal_moves:self.invalid_pv_suffix+=1;break
      q.push(move);self.add(q);self.pv_prefix_moves+=1
  need(roots==expected_moves,'root command coverage')
  good=[x['move'] for x in trace if 'forfeit' not in x]
  need(best[:len(good)]==good and len(best) in (len(good),len(good)+int(bool(trace and 'forfeit' in trace[-1]))),'bestmove trace coverage')
def external(out,plan_sha,summary_sha):
 planfile=out/'PLAN.json';sumfile=out/'SUMMARY-stage300.json';need(sha(planfile)==plan_sha and sha(sumfile)==summary_sha,'frozen PLAN/summary pins')
 plan=read(planfile);summ=read(sumfile);c=plan['config']
 need(summ['status'] in ('COMPLETE_STAGE_RAW_ONLY','COMPLETE_STAGE') and summ['plan_sha256']==plan_sha and summ['stage_games_per_candidate']==300 and summ['research_only'] and not summ['production_promotion'],'completed external stage300 only')
 need(c['opening_seed']==244420069 and c['stages']==[30,100,300] and c['time_control']==dict(base_ms=10000,increment_ms=100,threads=1,hash_mb=64,max_plies=300) and c['research_only'] and not c['train_authorization'],'exact external protocol')
 ids=[x['id'] for x in c['candidates']];need(ids==['A69','B69'] and len(plan['openings'])==150,'exact pair plan')
 expected=set();counts={cid:collections.defaultdict(collections.Counter) for cid in ids};total=0;C=Collector();res_hashes=[]
 for i,op in enumerate(plan['openings']):
  need(op['pair']==i,'opening order');b=C.replay(op['moves']);need(b.fen(en_passant='fen')==op['fen'] and uc.canonical(b).hex()==op['canonical_sha256'],'opening identity')
  for cid in ids:
   for color in (0,1):
    gd=out/f'pair-{i:04d}-{cid}-c{color}';jp=gd/'RESULT.json';expected.add(jp.relative_to(out).as_posix());g=read(jp);need(g['plan_sha256']==plan_sha and g['candidate']==cid and g['candidate_color']==color,'result identity')
    uc.validate_game(g,op)
    # Exact expected artifact scope and pinned raw logs.
    attempt=f"attempt-{g['attempt']:03d}"
    need(g['pgn_file']==f'{attempt}/game.pgn','exact PGN path')
    expected_logs={f'{attempt}/{side}/{fname}' for side in ('white','black') for fname in ('uci.log','stderr.log')}
    need(set(g['raw_log_sha256'])==expected_logs,'all four raw logs required')
    need(sha(gd/g['pgn_file'])==g['pgn_sha256'] and all(sha(gd/f)==h for f,h in g['raw_log_sha256'].items()),'PGN/log hash mismatch')
    moves=list(g['opening_moves']);turn={0:[],1:[]};tr={0:[],1:[]}
    for r in g['trace']:
     turn[r['side']].append(list(moves));tr[r['side']].append(r)
     if 'forfeit' not in r:moves.append(r['move'])
    b=C.replay(moves);need(b.fen(en_passant='fen')==g['final_fen'],'full game replay')
    with (gd/g['pgn_file']).open() as f:
     pgn=chess.pgn.read_game(f);need(pgn is not None and not pgn.errors and chess.pgn.read_game(f) is None,'single legal PGN')
    need([m.uci() for m in pgn.mainline_moves()]==moves and pgn.headers['Result']==g['result'] and pgn.headers['White']==g['white'] and pgn.headers['Black']==g['black'] and pgn.headers['TimeControl']=='10+0.1' and pgn.headers['Pair']==str(i),'PGN exact game identity')
    for si,side in enumerate(('white','black')):C.logs(gd/f'{attempt}/{side}/uci.log',turn[si],si,tr[si])
    w={1:'W',.5:'D',0:'L','*':'censored'}[g['score']];term=g['termination']
    if term in ('timeout','engine_crash','illegal_move'):term+=':candidate' if g['score']==0 else ':reference'
    counts[cid][op['reference']][w]+=1;counts[cid][op['reference']][term]+=1
    res_hashes.append((jp.relative_to(out).as_posix(),sha(jp)));total+=1
 need(total==600 and {p.relative_to(out).as_posix() for p in out.glob('pair-*/RESULT.json')}==expected,'exact completion and no extra scored results')
 if summ['status']=='COMPLETE_STAGE_RAW_ONLY':
  need(summ['conditional_elo'] is None and summ['candidates']=={k:{r:dict(v) for r,v in n.items()} for k,n in counts.items()},'raw summary recomputation')
 else:
  for cid in ids:
   for ref,z in counts[cid].items():need(all(summ['candidates'][cid]['reference_counts'][ref][k]==z[k] for k in ('W','D','L','censored')),'rated summary count recomputation')
 C.drain();need(len(C.keys)>0,'external digest output')
 return np.array(sorted(C.keys),dtype='<u8'),dict(external_plan_sha256=plan_sha,external_stage300_summary_sha256=summary_sha,external_games=total,external_result_index_sha256=hashlib.sha256(json.dumps(res_hashes,separators=(',',':')).encode()).hexdigest(),external_key_count=len(C.keys),external_pv_lines=C.pv_lines,external_legal_pv_prefix_moves=C.pv_prefix_moves,external_invalid_pv_suffixes=C.invalid_pv_suffix,external_coverage='all 150 planned opening starts and prefixes, 600 full legal played paths, all syntactically valid legal emitted PV prefixes, no search-internal position claim')
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--external',type=Path,required=True);a.add_argument('--plan-sha',required=True);a.add_argument('--summary-sha',required=True);a.add_argument('--extra-match',action='append',required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--all-accessible-confirmed',action='store_true');z=a.parse_args()
 check_helpers();need(z.all_accessible_confirmed and len(z.extra_match)==6 and len(set(scale.PRIOR9+z.extra_match))==15 and all(re.fullmatch('[a-f0-9]{64}',h) for h in z.extra_match),'exact 15 prior summaries and complete accessible attestation')
 need(not z.out.exists(),'fresh exclusion destination')
 external_keys,proof=external(z.external,z.plan_sha,z.summary_sha)
 prior=scale.expanded_match_keys(hm,z.extra_match);need(len(prior)>0,'prior match digests')
 union=np.union1d(prior,external_keys).astype('<u8');z.out.mkdir(parents=True)
 p=z.out/'additional-accessible-exclusions.u64';union.tofile(p)
 receipt=dict(file=p.name,sha256=sha(p),count=len(union),research_only=True,external_calibration_frozen_and_completed_paths_covered=True,all_accessible_prior_match_paths_covered=True,prior_match_sha256s=scale.PRIOR9+z.extra_match,prior_match_key_count=len(prior),missing_local_holdouts=8,cross_cloud_join_pending=True,coverage=['exact 15 prior complete pinned summary/raw path sets incl legacy technical paths via train_scale helper','external stage300 exact plan/results/PGN/hash and legal emitted PV replay; no raw files exported'],**proof)
 write(z.out/'EXCLUSION_RECEIPT.json',receipt);print('EXCLUSION_RECEIPT_SHA256',sha(z.out/'EXCLUSION_RECEIPT.json'),flush=True);print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=='__main__':main()
