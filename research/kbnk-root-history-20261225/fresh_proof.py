import chess,chess.engine,chess.pgn,numpy as np,pathlib,json,hashlib,csv,random
P=pathlib.Path('.').resolve();B=P.parents[1];old=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13';net=old/'blackthink.bnn';table=P.parent/'kbnk-conversion/TABLE.i16'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(table)=='6dd5951878141e2902a28a357bbdcbd442dd49a2c489ded2c6a66ed256e475df'
assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
d=np.fromfile(table,dtype='<i2');assert len(d)==2*10*64**3
sym=np.zeros((8,64),int)
for z in range(8):
 for s in range(64):
  a,b=s%8,s//8
  if z&1:a,b=b,a
  if z&2:a=7-a
  if z&4:b=7-b
  sym[z,s]=a+8*b
mn=sym.min(axis=0);amin=[s for s in range(64)if s==mn[s]];aid={s:i for i,s in enumerate(amin)};trans=[np.flatnonzero(sym[:,s]==mn[s])for s in range(64)]
def state_id(b,strong):
 a=b.king(strong);c=b.king(not strong);bi=list(b.pieces(chess.BISHOP,strong));kn=list(b.pieces(chess.KNIGHT,strong));assert len(bi)==len(kn)==1
 t=int(b.turn!=strong);return min(((((t*10+aid[sym[z,a]])*64+sym[z,c])*64+sym[z,bi[0]])*64+sym[z,kn[0]])for z in trans[a])
def dtm(b,strong):return -1 if b.is_insufficient_material()else int(d[state_id(b,strong)])
def board_of(id):
 n=id;kn=n%64;n//=64;bi=n%64;n//=64;wk=n%64;n//=64;sk=amin[n%10];t=n//10
 b=chess.Board(None);b.set_piece_at(sk,chess.Piece(chess.KING,True));b.set_piece_at(wk,chess.Piece(chess.KING,False));b.set_piece_at(bi,chess.Piece(chess.BISHOP,True));b.set_piece_at(kn,chess.Piece(chess.KNIGHT,True));b.turn=(t==0)
 assert b.is_valid()and state_id(b,True)==id
 return b
prior=[chess.Board(r['fen'])for r in csv.DictReader((P.parent/'kbnk-dtm/ORACLE.tsv').open(),delimiter='\t')]
prior_ids={state_id(b,True)for b in prior}
# Fresh canonical positions: exact table positive, strong to move only, 16 per DTM third,
# selection purely fixed-seed DTM bins; mirrored colors get 96 actual games.
gen=random.Random(202612251728);pan=[]
for lo,hi in ((1,22),(23,44),(45,66)):
 elig=[int(i)for i in np.flatnonzero((d[:10*64**3]>=lo)&(d[:10*64**3]<=hi))if i not in prior_ids]
 gen.shuffle(elig)
 for i in elig[:16]:
  b=board_of(i);assert b.turn and dtm(b,True)==int(d[i]);pan.append(dict(id=i,fen=b.fen(),initial_dtm=int(d[i]),bin=[lo,hi]))
assert len(pan)==48 and len({q['id']for q in pan})==48
P.joinpath('FRESH-PANEL.json').write_text(json.dumps(pan,indent=2)+'\n')
# Actual historical duplicate before last capture: find legal 4-ply reversible cycle then
# a weak king captures a spare strong piece, reaching a known winning KBNK with halfmove0.
def history_case():
 for f in pan[:]:
  after=chess.Board(f['fen']);target=after.king(False)
  for origin in chess.SquareSet(chess.BB_KING_ATTACKS[target])&~after.occupied:
   for spare in (chess.ROOK,chess.KNIGHT,chess.PAWN):
    b=after.copy(stack=False);b.remove_piece_at(target);b.set_piece_at(origin,chess.Piece(chess.KING,False));b.set_piece_at(target,chess.Piece(spare,True));b.turn=False;b.halfmove_clock=0;b.fullmove_number=1
    cap=chess.Move(origin,target)
    if not b.is_valid()or cap not in b.legal_moves:continue
    for bk in list(b.legal_moves):
     if b.is_capture(bk):continue
     q=b.copy();q.push(bk)
     for wk in list(q.legal_moves):
      if q.is_capture(wk)or q.piece_type_at(wk.from_square)==chess.PAWN:continue
      t=q.copy();t.push(wk);back=chess.Move(bk.to_square,bk.from_square)
      if back not in t.legal_moves:continue
      t.push(back);wback=chess.Move(wk.to_square,wk.from_square)
      if wback not in t.legal_moves:continue
      t.push(wback)
      if t.board_fen()!=b.board_fen()or t.turn!=b.turn or not t.is_repetition(2)or cap not in t.legal_moves:continue
      t.push(cap)
      if t.board_fen()==after.board_fen()and t.turn and t.halfmove_clock==0 and dtm(t,True)>0:return t
 raise AssertionError('no legal history case')
opts={'Threads':1,'Hash':64,'EvalFile':str(net),'EvalMode':'nnue','PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1,'NodeTM':0,'OwnBook':False}
pgns=[];records=[];guards=[]
with chess.engine.SimpleEngine.popen_uci(str(P/'build/blackthink')) as e, chess.engine.SimpleEngine.popen_uci(str(old/'blackthink')) as ref, chess.engine.SimpleEngine.popen_uci(str(P.parent/'kbnk-root/build/blackthink')) as oldroot:
 e.configure(opts);ref.configure(opts);oldroot.configure({**opts,'KbnkRootFile':str(table)})
 def node_result(engine,b):
  r=engine.play(b,chess.engine.Limit(nodes=50000),game=object(),info=chess.engine.INFO_ALL)
  return [r.move.uci(),r.info.get('nodes'),r.info.get('depth'),str(r.info.get('score')),[x.uci()for x in r.info.get('pv',[])]]
 for f in (chess.STARTING_FEN,pan[0]['fen']):
  b=chess.Board(f);a=node_result(ref,b);z=node_result(e,b);assert a==z;guards.append(dict(case='default_off_nodes',fen=f,result=z))
 e.configure({'KbnkRootFile':str(table)})
 for f in (chess.STARTING_FEN,pan[0]['fen']):
  b=chess.Board(f);a=node_result(ref,b);z=node_result(e,b);assert a==z;guards.append(dict(case='loaded_explicit_nodes',fen=f,result=z))
 history=history_case()
 a=oldroot.play(history,chess.engine.Limit(time=.05),game=object(),info=chess.engine.INFO_ALL);z=e.play(history,chess.engine.Limit(time=.05),game=object(),info=chess.engine.INFO_ALL)
 assert 'KBNKRoot self-generated' not in a.info.get('string','') and 'KBNKRoot self-generated' in z.info.get('string','')
 guards.append(dict(case='real_capture_after_duplicate_history',start_fen=history.root().fen(),history=[m.uci()for m in history.move_stack],final_fen=history.fen(),old_advised=False,new_advised=True,new_bestmove=z.move.uci()))
 for id,r in enumerate(pan):
  for mirror in (False,True):
   b=chess.Board(r['fen']);strong=b.turn
   if mirror:b=b.mirror();strong=b.turn
   initial=dtm(b,strong);assert initial==r['initial_dtm'];g=chess.pgn.Game();g.setup(b);nd=g;hist=[];token=object()
   while not b.is_game_over(claim_draw=True):
    cur=dtm(b,strong);assert cur>0
    if b.turn==strong:
     z=e.play(b,chess.engine.Limit(time=.05),game=token,info=chess.engine.INFO_ALL);m=z.move
     assert m in b.legal_moves and 'KBNKRoot self-generated exact DTM' in z.info.get('string',''),z.info
    else:
     options=[]
     for x in b.legal_moves:
      b.push(x);v=dtm(b,strong);b.pop();options.append((v,x.uci(),x))
     best=max(v for v,_,_ in options);m=min((s,x)for v,s,x in options if v==best)[1]
    b.push(m);nd=nd.add_variation(m);child=dtm(b,strong);assert child==cur-1,(id,cur,child)
    hist.append({'move':m.uci(),'dtm_before':cur,'dtm_after':child})
   assert b.is_checkmate() and len(hist)==initial
   g.headers.update({'White':'Advisor' if strong else 'Exact defense','Black':'Exact defense' if strong else 'Advisor','Result':'1-0'if strong else '0-1','Round':f'{id}.{int(mirror)}'})
   records.append(dict(id=id,mirror=mirror,initial_dtm=initial,plies=len(hist),moves=hist,pgn=str(g)));pgns.append(str(g))
   print(id,mirror,initial,'mate',flush=True)
(P/'GAMES.pgn').write_text('\n\n'.join(pgns)+'\n');(P/'RAW.json').write_text(json.dumps(records,indent=2)+'\n')
(P/'REPORT.json').write_text(json.dumps(dict(scope='fresh canonical KBNK 48 FEN + color mirrors actual opt-in UCI finite-time advisor vs exact defense; actual capture history fix; no Elo or training claim',actual_games=len(records),mate_count=len(records),play_plies=sum(r['plies']for r in records),table_sha256=sha(table),fresh_panel_sha256=sha(P/'FRESH-PANEL.json'),guards=guards,default_off=True,training_authorized=False),indent=2)+'\n')
