#!/usr/bin/env python3
"""Independent, final E077 source-only gate. Requires finalized report/manifest and explicit --terminal.
No engine execution, no labels, no training or raw-data export. Read only.
"""
import argparse,collections,hashlib,io,json,math,os,struct,sys
from pathlib import Path
import chess,chess.pgn
B=Path.cwd();D=B/'day25-expansion';O=D/'agent05-fresh-source-small';RUN='AG07-E077-FINAL-SOURCE-AUDIT-20261225T2005Z'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'))
from opening_keys import digest as reference_digest
PIN_DRIVER='f6930115253d74925a74f61b3740077c66010b1b66cb7ae1fd12778ee4c44335'
PIN_CONTRACT='47cd5276b6f31c5c17ae0a7cded31fc3e67ec6c961f7dafbb7565456da29ee96'
PIN_HOLD='67a7f7dec40359976549045cc130800893858c68977d54a0ef516ddd65900c68'
PIN_JOBS='f03d184f05cdfe1b114b2c40cd58beee2a0fcde558bd1266e4688504d049cdc5'
PIN_BINARY='d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920'
PIN_NET='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
BLOCKED={2600253143,2600253713};BASE=2600250000;ATTEMPTS=6000;BATCH=32
CAPS={'train':4000,'validation':1000};MINIMA={'legal_ep':.002,'repetition2':.02,'halfmove50':.03,'promo':.03,'forcing2':.50,'pawnonly':.01,'reciprocal_rook':.05,'passed_pawn':.20}
ARUN='AG05-FRESH-SOURCE-20261225T2002Z'
def ck(x,msg):
 if not x:raise ValueError(msg)
def canon(q):return json.dumps(q,sort_keys=True,separators=(',',':')).encode()
def h(v):return hashlib.sha256(v).hexdigest()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
 with p.open() as f:
  for l in f:yield json.loads(l)
def key(b):
 # independent implementation of network-visible symmetric identity.
 pcs=[(sq,(0 if p.color else 6)+p.piece_type-1) for sq,p in b.piece_map().items()]
 options=[]
 for mask in (0,7,56,63):
  mir=bool(mask&56);n=bytearray(16);occ=0
  mapped=sorted((sq^mask,(code+6)%12 if mir else code) for sq,code in pcs)
  for i,(sq,code) in enumerate(mapped):occ|=1<<sq;n[i//2]|=code<<(4*(i%2))
  options.append(struct.pack('<Q',occ)+bytes(n)+bytes([0 if b.turn!=mir else 1]))
 return h(min(options))
def split(i):return 'validation' if hashlib.sha256(f'{ARUN}:SPLIT:{i}'.encode()).digest()[0]<52 else 'train'
def reason(b):
 if b.is_checkmate():return 'checkmate'
 if b.is_stalemate():return 'stalemate'
 if b.is_insufficient_material():return 'insufficient'
 if b.halfmove_clock>=150:return '75'
 if b.halfmove_clock>=100:return '50'
 if b.is_repetition(3):return 'threefold'
 return None
def legal_step(b,u):
 m=chess.Move.from_uci(u);ck(m in b.legal_moves,'illegal move in game');b.push(m)
def features(b):
 pc=chess.popcount(b.occupied);moves=list(b.legal_moves)
 passed=False
 for color in (chess.WHITE,chess.BLACK):
  for sq in b.pieces(chess.PAWN,color):
   passed |= not any(abs(chess.square_file(t)-chess.square_file(sq))<=1 and ((chess.square_rank(t)>chess.square_rank(sq)) if color else (chess.square_rank(t)<chess.square_rank(sq))) for t in b.pieces(chess.PAWN,not color))
 return dict(passed_pawn=bool(passed),fen=b.fen(en_passant='fen'),canonical_sha256=key(b),phase='endgame' if pc<=12 else 'middlegame' if pc<=24 else 'opening',
  stm='white' if b.turn else 'black',legal_ep=b.has_legal_en_passant(),repetition2=b.is_repetition(2),halfmove50=b.halfmove_clock>=50,
  promo=any(m.promotion for m in moves),forcing2=sum(b.is_capture(m) or b.gives_check(m) or bool(m.promotion) for m in moves)>=2,
  pawnonly=not(b.knights|b.bishops|b.rooks|b.queens),reciprocal_rook=bool(b.pieces(chess.ROOK,True) and b.pieces(chess.ROOK,False)))
def selftest():
 import random
 rng=random.Random(202612252005);b=chess.Board();n=0
 for _ in range(160):
  ck(key(b)==reference_digest(b),'independent canonical mismatch');n+=1
  if reason(b):b=chess.Board()
  else:b.push(rng.choice(sorted(b.legal_moves,key=lambda m:m.uci())))
 ck(reason(chess.Board('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1'))=='stalemate','stalemate fixture')
 b=chess.Board()
 for m in ['g1f3','g8f6','f3g1','f6g8']*2:legal_step(b,m)
 ck(reason(b)=='threefold' and features(b)['repetition2'],'repeat fixture')
 ck(reason(chess.Board('7k/8/8/8/8/8/P7/K7 w - - 100 51'))=='50','halfmove fixture')
 b=chess.Board()
 for m in ['e2e4','a7a6','e4e5','d7d5']:legal_step(b,m)
 ck(features(b)['legal_ep'] and b.fen(en_passant='fen').split()[3]=='d6','ep fixture')
 ck(key(b)==reference_digest(b),'ep canonical')
 print(json.dumps({'run':RUN,'selftest':'PASS','canonical_reference_positions':n+1,'terminal_state_fixtures':4,'no_source_read':True}))
def audit():
 names=('CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json')
 ck(all((O/n).is_file() and not (O/n).is_symlink() for n in names),'final manifests missing; blocked, no labels')
 ck(not any(p.name.startswith('.pending-') for p in O.iterdir()),'pending file present; producer not terminal or failed')
 contract=json.loads((O/names[0]).read_text());report=json.loads((O/names[4]).read_text())
 ck(sha(O/names[0])==PIN_CONTRACT and sha(O/names[1])==PIN_HOLD and sha(O/names[2])==PIN_JOBS,'final input identity')
 ck(contract['self_sha256']==PIN_DRIVER and sha(D/'agent05-source-driver/fresh_source_small.py')==PIN_DRIVER and contract['source_only'] and not contract['labels_authorized'] and not contract['training_authorized'] and not contract['historical_clearance'],'source-only scope')
 ck(sha(B/'gen17-night/selfplay_equalgame_scout_realized_noteacher')==PIN_BINARY and sha(B/'gen17-recovery/gen13-c0.bnn')==PIN_NET,'engine/network pins')
 rowsha=sha(O/names[3]);ck(report['source_rows_sha256']==rowsha and report['contract_sha256']==PIN_CONTRACT and not report['training_authorized'] and not report['labels_authorized'],'report identity/scope')
 ck(report['run']==ARUN and report['status'] in ('SOURCE_GATE_REVIEW_PENDING','SOURCE_GATE_BLOCK'),'report reason')
 panel=set();arms=collections.Counter()
 for q in rows(O/names[1]):
  b=chess.Board();ks=[]
  for n,m in enumerate(q['moves_uci'],1):
   legal_step(b,m)
   if n>=10:ks.append(key(b))
  ck(n==12 and ks==q['suffix_keys'] and key(b)==reference_digest(b) and q['fen']==b.fen(en_passant='fen') and len(set(ks))==3 and not panel.intersection(ks),'holdout mismatch')
  panel.update(ks);arms[q['arm']]+=1
 ck(arms=={'node':128,'time':256} and len(panel)==1152,'holdout size')
 jobs=list(rows(O/names[2]));ck([j['index'] for j in jobs]==list(range(BASE,BASE+ATTEMPTS)),'source jobs ids')
 job_map={j['index']:j for j in jobs}
 selected=list(rows(O/names[3]));bygame=collections.defaultdict(dict);ids=set();endpoints=set();cells=collections.Counter();counts=collections.Counter();stats={k:collections.Counter() for k in CAPS}
 for q in selected:
  i=q['index'];ply=q['ply'];k=q['canonical_sha256'];sp=q['split']
  ck(i in job_map and i not in BLOCKED and sp==split(i) and sp in CAPS,'excluded/invalid source split or id')
  ck(q['id'] not in ids and k not in endpoints and k not in panel,'row duplicate or holdout endpoint');ids.add(q['id']);endpoints.add(k)
  ck(ply not in bygame[i] and ply>=16 and (ply-16)%3==0,'row ply/stride')
  bygame[i][ply]=q;cells[(sp,q['phase'],q['stm'])]+=1;counts[sp]+=1
  for f in MINIMA:ck(type(q[f]) is bool,'invalid bool '+f);stats[sp][f]+=int(q[f])
 for i,p in bygame.items():
  a=sorted(p);ck(len(a)<=4 and all(y-x>=12 for x,y in zip(a,a[1:])),'game spacing/cap')
 # Exact raw receipts, no partial files. All attempts ordered; independently reconstruct every retained game's entire history.
 rawfiles=sorted(O.glob('RAW-*.json'));ck([p.name for p in rawfiles]==[f'RAW-{b:06d}.json' for b in range(0,ATTEMPTS,BATCH)],'incomplete/extra raw batch set')
 pathkeys=set();game_by_key=collections.defaultdict(set);allraw=set();native=collections.Counter();selected_term=collections.Counter();verified_rows=0;selected_plies=0;nodes=0;selected_seen=set();all_source_counts=collections.Counter()
 for b,p in zip(range(0,ATTEMPTS,BATCH),rawfiles):
  r=json.loads(p.read_text());subset=jobs[b:b+BATCH];inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n' for j in subset).encode()
  ck(r['batch']==b and r['exit']==0 and r['input_sha256']==h(inp) and r['raw_stdout_sha256']==h(r['stdout_utf8'].encode()) and r['stderr_sha256']==h(r['stderr_utf8'].encode()) and r['source_binary_sha256']==PIN_BINARY,'raw batch integrity')
  cmd=r['cmd'];ck(Path(cmd[0]).name=='selfplay_equalgame_scout_realized_noteacher' and Path(cmd[2]).name=='gen13-c0.bnn' and cmd[1]=='--eval-file' and cmd[3:]==['--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5'],'raw cmd drift')
  rr=[json.loads(l) for l in r['stdout_utf8'].splitlines()];ck([q['index'] for q in rr]==[j['index'] for j in subset],'raw index order')
  for g,j in zip(rr,subset):
   i=g['index'];s=g['stats'];ms=g['moves'];n=g['over'];allraw.add(i);native[n]+=1
   ck(ms[:12]==j['moves_uci'] and 12<=len(ms)<=300 and g['samples']==[] and s['nodes_sampled']==s['searches_sampled']==0 and s['nodes_are_real'] is True,'raw source-only contract')
   ck(s['searches_fast']==len(ms)-12 and 0<=s['nodes_fast']<=2500*s['searches_fast'] and 0<=s['nodes_scout']<=20000,'raw node bounds')
   nodes+=s['nodes_scout']+s['nodes_fast']
   if n=='opening_rejected':
    ck(not s['scout_accepted'] and len(ms)==12,'scout rejection mismatch');all_source_counts['opening_rejected']+=1
   else:
    ck(s['scout_accepted'] and s['nodes_scout']==20000 and s['scout_depth']>=2 and abs(s['scout_cp'])<=100,'scout accepted invalid')
    all_source_counts['censored' if n=='ply-limit' else 'terminal_native']+=1
   if i not in bygame:continue
   ck(i not in selected_seen,'selected game duplicate');selected_seen.add(i);board=chess.Board();gh=h(canon(g));rp=bygame[i]
   ck(n not in ('opening_rejected','ply-limit') and s['scout_accepted'],'selected nonterminal/scout reject')
   for ply,u in enumerate(ms,1):
    ck(reason(board) is None,'game continued after actual terminal/repetition/rule50')
    legal_step(board,u);selected_plies+=1
    if ply>=10:
     k=key(board);pathkeys.add(k);game_by_key[k].add(i);ck(k not in panel,'selected full game new holdout overlap')
    if ply in rp:
     q=rp[ply];ck(ply<len(ms) and reason(board) is None and not board.is_check(),'selected terminal/check position')
     f=features(board);ck(f['canonical_sha256']==reference_digest(board),'independent key mismatch')
     ck(all(q[k]==v for k,v in f.items()) and q['history_sha256']==h(canon(ms[:ply])) and q['game_sha256']==gh and q['id']==h(canon([gh,ply,f['canonical_sha256']])),'row independent history/state/hash mismatch')
     verified_rows+=1
   ck(reason(board)==n,'native vs independent exact terminal reason mismatch');selected_term[n]+=1
 ck(allraw==set(job_map) and selected_seen==set(bygame) and verified_rows==len(selected) and report['actual_nodes']==nodes,'raw total/selected mismatch')
 ck(sum(report['game_counts'].values())==ATTEMPTS and report['game_counts'].get('opening_rejected',0)==all_source_counts['opening_rejected'] and report['game_counts'].get('censored',0)==all_source_counts['censored'] and report['game_counts'].get('complete',0)+report['game_counts'].get('test_overlap',0)==all_source_counts['terminal_native'],'report raw counts mismatch')
 print('selected legal games verified',len(bygame),'rows',verified_rows,'plies',selected_plies,'unique path keys',len(pathkeys),file=sys.stderr,flush=True)
 # Historical replay: no historical records exported. Endpoint overlap on every pinned source; full-game overlap on known historical test paths.
 refs=contract['exclusions']['refs'];hist=collections.Counter();hist_games=set();mixed_games=set();endpoint_hits=set();extra_refs={};pgn_games=0;prior_plies=0
 endpoint_u={int.from_bytes(bytes.fromhex(k)[:8],'little'):k for k in endpoints};path_u={int.from_bytes(bytes.fromhex(k)[:8],'little'):k for k in pathkeys}
 ck(len(endpoint_u)==len(endpoints) and len(path_u)==len(pathkeys),'64-bit digest collision among selected positions; fail closed')
 def mark(k,kind,full=False):
  if k in endpoints:endpoint_hits.add(k);hist['endpoint:'+kind]+=1
  if full and k in pathkeys:hist['fullpath:'+kind]+=1;hist_games.update(game_by_key[k])
 def scan_game(b,mvs,kind,full):
  nonlocal pgn_games,prior_plies
  isolated=b.fen()!=chess.STARTING_FEN
  if isolated:mark(key(b),kind,full)
  for ply,m in enumerate(mvs,1):
   ck(m in b.legal_moves,'historical illegal move');b.push(m);prior_plies+=1
   if isolated or ply>=10 or b.ply()>=10:mark(key(b),kind,full)
  pgn_games+=1
 for name,expected in sorted(refs.items()):
  f=B/name;ck(f.is_file() and not f.is_symlink() and sha(f)==expected,'historical input SHA mismatch '+name)
  if f.suffix=='.u64':
   test_any='tierA' in name or 'tierB' in name or 'static-tech' in name
   mixed='claude-1114' in name
   with f.open('rb') as inp:
    while chunk:=inp.read(524288):
     for (v,) in struct.iter_unpack('<Q',chunk):
      if v in endpoint_u:endpoint_hits.add(endpoint_u[v]);hist['endpoint:u64']+=1
      if v in path_u and (test_any or mixed):
       k=path_u[v];hist['fullpath:u64-test' if test_any else 'fullpath:u64-claude-mixed']+=1
       if test_any:hist_games.update(game_by_key[k])
       if mixed:mixed_games.update(game_by_key[k])
  elif f.suffix=='.pgn':
   with f.open() as fd:
    while (g:=chess.pgn.read_game(fd)) is not None:
     ck(not g.errors,'historical PGN corrupt '+name);scan_game(g.board(),g.mainline_moves(),'prior-PGN',True)
  elif f.suffix=='.jsonl':
   for q in rows(f):
    for k in ('network_symmetry_sha256','canonical_sha256'):
     if k in q:mark(q[k],'prior-row',False)
    for k in q.get('suffix_keys',[]):mark(k,'prior-reserve',True)
    if f.name=='COMPLETE-GAMES.jsonl':scan_game(chess.Board(),(chess.Move.from_uci(m) for m in q['moves']),'prior-source-game',False)
  elif f.suffix=='.tsv':
   for l in f.open():
    c=l.strip().split('\t')
    if not c or len(c)<2:continue
    try:b=chess.Board(c[-2]);mark(key(b),'prior-opening',True)
    except ValueError:pass # actual existing PGNs/reserves checked; legacy header not a position.
 # Explicit previously unlisted authorized actual B002/A019 paths. No protected held-outs.
 for f in [B/'compute-coordinator-20261225/BT-B-002/games.pgn',*(B/'compute-coordinator-20261225/BT-A-019/raw').glob('*.jsonl')]:
  if not f.is_file() or str(f.relative_to(B)) in refs:continue
  extra_refs[str(f.relative_to(B))]=sha(f)
  if f.suffix=='.pgn':
   with f.open() as fd:
    while (g:=chess.pgn.read_game(fd)) is not None:
     ck(not g.errors,'historical extra PGN corrupt');scan_game(g.board(),g.mainline_moves(),'extra-prior-PGN',True)
  else:
   for q in rows(f):
    for txt in q['pgn']:
     g=chess.pgn.read_game(io.StringIO(txt));ck(not g.errors,'extra historical embedded PGN corrupt');scan_game(g.board(),g.mainline_moves(),'extra-prior-PGN',True)
 # Quotas exact per split/phase/STM. Missing counts remain failure, no reweight/relabel.
 expected={(sp,p,stm):goal//(4 if p=='middlegame' else 8) for sp,goal in CAPS.items() for p in ('opening','middlegame','endgame') for stm in ('white','black')}
 count_ok=all(cells[k]==v for k,v in expected.items()) and sum(cells.values())==sum(CAPS.values())
 ck(all(cells[k]<=v for k,v in expected.items()),'cell exceeds prereg quota')
 rarebad=[f'{sp}:{k}' for sp,goal in CAPS.items() for k,v in MINIMA.items() if stats[sp][k]<math.ceil(goal*v)]
 cellout={'|'.join(k):v for k,v in cells.items()};reported_cells={k:v for k,v in report['cells'].items() if v}
 ck(cellout==reported_cells and {k:counts[k] for k in CAPS}=={k:report['counts'].get(k,0) for k in CAPS} and all(stats[sp][k]==report['stats'][sp][k] for sp in CAPS for k in MINIMA) and rarebad==report['failed_quotas'] and report['quota_minima']==MINIMA and report['source_count_pass']==count_ok,'aggregate quota mismatch')
 contamination=bool(endpoint_hits or hist_games or mixed_games)
 strict_pass=bool(count_ok and not rarebad and not contamination and report['status']=='SOURCE_GATE_REVIEW_PENDING')
 print(json.dumps({'run':RUN,'status':'INDEPENDENT_SOURCE_GATE_REVIEW_PENDING' if strict_pass else 'INDEPENDENT_SOURCE_GATE_BLOCK','read_only':True,'selected_manifest_sha256':rowsha,'report_sha256':sha(O/names[4]),'contract_sha256':PIN_CONTRACT,'holdout_sha256':PIN_HOLD,'jobs_sha256':PIN_JOBS,'actual_nodes':nodes,'all_source_attempts':len(allraw),'raw_batches_verified':len(rawfiles),'selected_rows_verified':verified_rows,'selected_game_count':len(bygame),'selected_game_plies':selected_plies,'selected_termination_counts':dict(selected_term),'blocked_source_ids_absent':True,'unique_selected_keys':len(endpoints),'unique_selected_ids':len(ids),'selected_full_path_keys':len(pathkeys),'new_holdout_overlap':0,'historical_endpoint_overlap_unique':len(endpoint_hits),'historical_known_test_overlap_games':len(hist_games),'historical_mixed_claude_overlap_games_unresolved':len(mixed_games),'historical_hits_nonexclusive':dict(hist),'historical_inputs_verified':len(refs),'extra_historical_path_refs':extra_refs,'historical_games_replayed':pgn_games,'historical_plies_replayed':prior_plies,'known_missing_exclusions':contract['exclusions']['missing'],'phase_stm_count_pass':count_ok,'counts':dict(counts),'cells':cellout,'rare_gate_failures':rarebad,'rare_stats':{k:dict(v) for k,v in stats.items()},'training_authorized':False,'labels_authorized':False,'champion_approved':False},sort_keys=True))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--terminal',action='store_true');p.add_argument('--selftest',action='store_true');a=p.parse_args()
 if a.selftest:selftest()
 elif a.terminal:audit()
 else:p.error('explicit terminal coordinator acknowledgement required')
