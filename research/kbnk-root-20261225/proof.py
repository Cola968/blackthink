import chess,chess.engine,chess.pgn,numpy as np, pathlib,json,hashlib,csv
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
def dtm(b,strong):
 if b.is_insufficient_material():return -1
 a=b.king(strong);c=b.king(not strong);bi=list(b.pieces(chess.BISHOP,strong));kn=list(b.pieces(chess.KNIGHT,strong))
 assert len(bi)==len(kn)==1
 t=int(b.turn!=strong);q=min(((((t*10+aid[sym[z,a]])*64+sym[z,c])*64+sym[z,bi[0]])*64+sym[z,kn[0]])for z in trans[a]);return int(d[q])
rows=[r for r in csv.DictReader((P.parent/'kbnk-dtm/ORACLE.tsv').open(),delimiter='\t') if r['stm']=='0' and int(r['dtm'])>=45];assert len(rows)==12
opts={'Threads':1,'Hash':64,'EvalFile':str(net),'EvalMode':'nnue','PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1,'NodeTM':0,'OwnBook':False}
pgns=[];records=[];guard=[]
with chess.engine.SimpleEngine.popen_uci(str(P/'build/blackthink')) as e, chess.engine.SimpleEngine.popen_uci(str(old/'blackthink')) as ref:
 e.configure(opts);ref.configure(opts)
 # default OFF and explicit nodes remain ordinary exact original search.
 def node_result(engine,b):
  r=engine.play(b,chess.engine.Limit(nodes=50000),game=object(),info=chess.engine.INFO_ALL)
  return [r.move.uci(),r.info.get('nodes'),r.info.get('depth'),str(r.info.get('score')),[x.uci()for x in r.info.get('pv',[])]]
 for f in (chess.STARTING_FEN,rows[0]['fen']):
  b=chess.Board(f);a=node_result(ref,b);z=node_result(e,b);assert a==z,(a,z);guard.append({'case':'default_off_nodes','fen':f,'result':a})
 e.configure({'KbnkRootFile':str(table)})
 for f in (chess.STARTING_FEN,rows[0]['fen']):
  b=chess.Board(f);a=node_result(ref,b);z=node_result(e,b);assert a==z,(a,z);guard.append({'case':'loaded_explicit_nodes','fen':f,'result':a})
 for id,r in enumerate(rows):
  for mirror in (False,True):
   b=chess.Board(r['fen']);strong=b.turn
   if mirror:b=b.mirror();strong=b.turn
   initial=dtm(b,strong);assert initial==int(r['dtm']);g=chess.pgn.Game();g.setup(b);nd=g;hist=[];token=object()
   while not b.is_game_over(claim_draw=True):
    cur=dtm(b,strong);assert cur>0
    if b.turn==strong:
     z=e.play(b,chess.engine.Limit(time=.05),game=token,info=chess.engine.INFO_ALL);m=z.move
     assert m in b.legal_moves
     assert 'KBNKRoot self-generated exact DTM' in z.info.get('string',''),z.info
    else:
     options=[]
     for x in b.legal_moves:
      b.push(x);v=dtm(b,strong);b.pop();options.append((v,x.uci(),x))
     best=max(v for v,_,_ in options);m=min((s,x)for v,s,x in options if v==best)[1]
    b.push(m);nd=nd.add_variation(m);child=dtm(b,strong);assert child==cur-1,(id,cur,child)
    hist.append({'move':m.uci(),'dtm_before':cur,'dtm_after':child})
   assert b.is_checkmate() and len(hist)==initial
   g.headers.update({'White':'Advisor' if strong else 'Exact defense','Black':'Exact defense' if strong else 'Advisor','Result':'1-0'if strong else '0-1','Round':f'{id}.{int(mirror)}'})
   records.append(dict(id=id,mirror=mirror,initial_dtm=initial,plies=len(hist),moves=hist,pgn=str(g)));pgns.append(str(g));print(id,mirror,initial,'mate',flush=True)
(P/'GAMES.pgn').write_text('\n\n'.join(pgns)+'\n');(P/'RAW.json').write_text(json.dumps(records,indent=2)+'\n')
(P/'REPORT.json').write_text(json.dumps(dict(scope='actual opt-in UCI root advisory proof vs deterministic exact max DTM defense; 12 prior hard FENs plus color mirrors; no search or Elo claim',actual_games=len(records),mate_count=len(records),play_plies=sum(r['plies']for r in records),table_sha256=sha(table),guards=guard,default_off=True,training_authorized=False),indent=2)+'\n')
