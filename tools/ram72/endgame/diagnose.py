"""Independent endgame cause experiment. All FEN/trajectories EVAL_ONLY, no training.
Depth curve: identical fresh starts, variable attacker budget, fixed default 20k defender.
Ablations: exact same starts, one isolated toggle on attacker, baseline defender.
"""
import argparse,collections,hashlib,json,random,re,sqlite3,statistics,time,os
from pathlib import Path
import chess,chess.engine,chess.syzygy,numpy as np
from targeted import gate_read,GATE,OWNER,PIECES
from produce_night_selfplay import telemetry,digest_hit
from verify_night_selfplay import orbit,sha,require,REC,board_from_key
NEW_OWNER='Sentinel_a6ab101c987c8191ad0f286d9cbc7f5a'
CLASSES=[('KPK','P','',4),('KPP-K','PP','',4),('KRP-KR','RP','R',6),('KR-KP','R','P',6),('KBN-K','BN','',3),('KBB-K','BB','',3),('KQ-KR','Q','R',3),('KRP-KBP','RP','BP',3),('KPPP-KPP','PPP','PP',3)]
BUDGETS=(10000,20000,40000,100000,200000); TOGGLES=('DiagNoLmr','DiagNoNmp','DiagNoRfp','DiagNoShallow')

def compose(seed,w,b):
 rng=random.Random(seed)
 for _ in range(1000):
  bo=chess.Board(None);bo.turn=bool(rng.randrange(2));bo.fullmove_number=1; sq=rng.sample(list(chess.SQUARES),2+len(w)+len(b));bo.set_piece_at(sq[0],chess.Piece(chess.KING,True));bo.set_piece_at(sq[1],chess.Piece(chess.KING,False))
  for s,p,c in zip(sq[2:],w+b,[True]*len(w)+[False]*len(b)):bo.set_piece_at(s,chess.Piece(PIECES[p],c))
  if not bo.is_valid() or bo.is_check() or bo.is_game_over(claim_draw=False) or any(bo.is_capture(m) or m.promotion for m in bo.legal_moves):continue
  if w=='BB':
   bs=list(bo.pieces(chess.BISHOP,True));
   if len(set(bool(chess.BB_SQUARES[s]&chess.BB_LIGHT_SQUARES) for s in bs))!=2:continue
  attacker=True
  if rng.randrange(2):bo=bo.mirror();attacker=False
  return bo,attacker
 raise ValueError('composition failed')

def oracle_open(path):
 rec=json.loads((path/'receipt.json').read_text());require(rec['status']=='VERIFIED_PUBLIC_SYZYGY_EVALUATION_ONLY','oracle not verified')
 for m in rec['files']:require(sha(path/m['file'])==m['sha256'] and (path/m['file']).stat().st_size==m['bytes'],'bad table hash')
 return chess.syzygy.open_tablebase(str(path),load_wdl=True,load_dtz=True,max_fds=32)

def oracle(tb,b,attacker):
 if len(b.piece_map())>5:return None,None
 try:
  sign=1 if b.turn==attacker else -1;return sign*tb.probe_wdl(b),sign*tb.probe_dtz(b)
 except (KeyError,ValueError):return None,None

def freeze(root,pilot,tbdir,out):
 require(not out.exists(),'manifest already exists');_,_,dig=gate_read(root/'quarantine-gate.json');tb=oracle_open(tbdir);seen=set();rows=[];counts=collections.Counter();reject=collections.Counter()
 # Exclude every previously retained targeted row, plus all known scopes and current general snapshot.
 for f in (pilot/'verified').glob('*.btd'):
  with f.open('rb') as stream:
   for rec in iter(lambda:stream.read(REC.size),b''):
    o,bb,cp,wdl,stm,gid=REC.unpack(rec);seen.add(orbit(board_from_key(o.to_bytes(8,'little')+bb+bytes([stm]))))
 db=sqlite3.connect('file:'+str(root/'night-dedup.sqlite')+'?mode=ro',uri=True,timeout=10)
 try:
  for ci,(name,w,b,target) in enumerate(CLASSES):
   # For 3–5-man, explicitly preselect independent evaluation-only theoretical wins; also 2 reference draws for practical types.
   desired={2:target,0:2} if name in ('KPK','KPP-K','KRP-KR','KR-KP') else ({2:target} if name in ('KBN-K','KBB-K','KQ-KR') else {None:target})
   for i in range(3000):
    if all(counts[(name,str(k))]>=v for k,v in desired.items()):break
    seed=202612399900000000+ci*10000+i;bo,at=compose(seed,w,b);key=orbit(bo)
    if key in seen or digest_hit(bo,dig) or db.execute('SELECT 1 FROM seen WHERE k=?',(key,)).fetchone():reject['overlap']+=1;continue
    wdl,dtz=oracle(tb,bo,at)
    if wdl not in desired or counts[(name,str(wdl))]>=desired[wdl]:reject['not_requested_reference_stratum']+=1;continue
    seen.add(key);counts[(name,str(wdl))]+=1;rows.append({'name':name,'seed':seed,'id':f'{name}-{i:04d}','fen':bo.fen(),'attacker':at,'wdl_reference':wdl,'dtz_reference':dtz,'key_sha':hashlib.sha256(key).hexdigest()})
  require(len(rows)>=30,'insufficient frozen independent starts')
 finally:db.close();tb.close()
 m={'scope':'EVAL_ONLY; no training; future general join required','owner':NEW_OWNER,'gate':GATE,'oracle_sha':sha(tbdir/'receipt.json'),'budgets':list(BUDGETS),'defender':20000,'starts':rows,'counts':{f'{k[0]}:{k[1]}':v for k,v in counts.items()},'rejected':dict(reject)};out.write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in m.items() if k!='starts'}),flush=True)

def configure(e,net,which=None):
 e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
 if which is not None:e.configure({k:int(k==which) for k in TOGGLES})

def parity(root,manifest,diag,out):
 exe,net,_=gate_read(root/'quarantine-gate.json');m=json.loads(manifest.read_text());rows=[]
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as a,chess.engine.SimpleEngine.popen_uci([str(diag)],timeout=20) as b:
  configure(a,net);configure(b,net,'OFF')
  for x in m['starts'][:12]:
   bo=chess.Board(x['fen'])
   for n in (10000,20000):
    p=[]
    for e in (a,b):
     q=e.play(bo,chess.engine.Limit(nodes=n),game=f'parity-{x["id"]}-{n}',info=chess.engine.INFO_ALL);p.append([q.move.uci(),*telemetry(q.info,q.move,n)])
    require(p[0]==p[1],'OFF parity failure');rows.append({'id':x['id'],'n':n,'result':p[0]})
 out.write_text(json.dumps({'status':'PASS_OFF_PARITY','pairs':len(rows),'diag_sha':sha(diag),'frozen_sha':sha(exe),'manifest_sha':sha(manifest),'rows':rows},indent=2));print('OFF parity',len(rows),flush=True)

def play(attack,defend,start,budget,variant,tb,deadline):
 bo=chess.Board(start['fen']);at=start['attacker'];uid=f'{start["id"]}-{budget}-{variant}';rows=[];lost=None;prev=None;nodes=0;elapsed=0.;result=None;termination='ply-cap'; claimable_attacker=0
 for ply in range(240):
  if time.monotonic()>deadline:termination='deadline';break
  o=bo.outcome(claim_draw=False)
  if o:result=o.result();termination=o.termination.name;break
  if bo.turn!=at and bo.can_claim_draw():result='1/2-1/2';termination='DEFENDER_LEGAL_DRAW_CLAIM';break
  if bo.turn==at and bo.can_claim_draw():claimable_attacker+=1
  wdl,dtz=oracle(tb,bo,at)
  if start['wdl_reference']==2 and wdl is not None and wdl<2 and lost is None:lost={'ply':ply,'wdl':wdl,'previous':prev}
  prev=wdl
  e=attack if bo.turn==at else defend;lim=budget if bo.turn==at else 20000; t=time.monotonic();q=e.play(bo,chess.engine.Limit(nodes=lim),game=uid,info=chess.engine.INFO_ALL);dt=time.monotonic()-t;require(q.move in bo.legal_moves,'illegal move');n,cp,depth,al=telemetry(q.info,q.move,lim);nodes+=n;elapsed+=dt
  rows.append({'uci':q.move.uci(),'nodes':n,'cp':cp,'depth':depth,'aligned':al,'wdl_attacker':wdl,'dtz_attacker':dtz,'clock':bo.halfmove_clock,'attacker_turn':bo.turn==at,'search_s':dt});bo.push(q.move)
 else:
  o=bo.outcome(claim_draw=False)
  if o:result=o.result();termination=o.termination.name
 o=bo.outcome(claim_draw=False)
 if result is None and o:result=o.result();termination=o.termination.name
 wdl,dtz=oracle(tb,bo,at)
 if start['wdl_reference']==2 and wdl is not None and wdl<2 and lost is None and not o:lost={'ply':len(rows),'wdl':wdl,'previous':prev}
 # Mate converts even if terminal oracle has no value; no result fabricated at cap.
 won=(result=='1-0' if at else result=='0-1') if result in ('1-0','0-1') else False
 return {'scope':'EVAL_ONLY','start_id':start['id'],'name':start['name'],'budget':budget,'variant':variant,'start':start['fen'],'attacker':at,'start_wdl':start['wdl_reference'],'moves':rows,'result':result,'termination':termination,'attacker_win':won,'lost_theoretical_win':lost,'final_wdl':wdl,'final_dtz':dtz,'claimable_attacker':claimable_attacker,'nodes':nodes,'search_seconds':elapsed}

def run(root,manifest,tbdir,diag,out,mode,seconds):
 exe,net,_=gate_read(root/'quarantine-gate.json');m=json.loads(manifest.read_text());require(m['owner']==NEW_OWNER and m['oracle_sha']==sha(tbdir/'receipt.json'),'wrong manifest');tb=oracle_open(tbdir);require(not out.exists(),'output exists');out.mkdir();t=time.monotonic();deadline=t+seconds;summary=collections.defaultdict(collections.Counter);finished=0
 variants=[('BASE',b) for b in BUDGETS] if mode=='depth' else [(v,20000) for v in TOGGLES];attack_exe=exe if mode=='depth' else diag
 try:
  with (out/'games.jsonl').open('x') as stream,chess.engine.SimpleEngine.popen_uci([str(attack_exe)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
   configure(attack,net);configure(defend,net)
   for i,start in enumerate(m['starts']):
    # Balanced cyclic order limits machine/time drift; same starts, fixed defender.
    for offset in range(len(variants)):
     v,b=variants[(offset+i)%len(variants)]
     if time.monotonic()>deadline:break
     if mode!='depth':attack.configure({n:int(n==v) for n in TOGGLES})
     g=play(attack,defend,start,b,v,tb,deadline);stream.write(json.dumps(g,separators=(',',':'))+'\n');stream.flush();os.fsync(stream.fileno());finished+=1;k=f'{v}:{b}:{start["name"]}:{start["wdl_reference"]}';z=summary[k];z['games']+=1;z['nodes']+=g['nodes'];z['search_ms']+=int(g['search_seconds']*1000);z['plies']+=len(g['moves']);z['won']+=g['attacker_win'];z['draw']+=g['result']=='1/2-1/2';z['lost']+=g['result'] in ('1-0','0-1') and not g['attacker_win'];z['unresolved']+=g['result'] is None;z['lost_reference_win']+=g['lost_theoretical_win'] is not None
    if time.monotonic()>deadline:break
 finally:tb.close()
 receipt={'status':'EVAL_ONLY_COMPLETE_MATRIX' if finished==len(m['starts'])*len(variants) and all(v['unresolved']>=0 for v in summary.values()) else 'EVAL_ONLY_PARTIAL_MATRIX','mode':mode,'owner':NEW_OWNER,'manifest_sha':sha(manifest),'oracle_receipt_sha':sha(tbdir/'receipt.json'),'attack_engine_sha':sha(attack_exe),'defender_engine_sha':sha(exe),'network_sha':sha(net),'source_sha':sha(__file__),'games':finished,'expected':len(m['starts'])*len(variants),'wall_seconds':time.monotonic()-t,'stats':{k:dict(v) for k,v in summary.items()},'ledger_sha':sha(out/'games.jsonl')};(out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in receipt.items() if k!='stats'}),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','parity','depth','ablate']);p.add_argument('--root',required=True);p.add_argument('--pilot');p.add_argument('--oracle',required=True);p.add_argument('--manifest',required=True);p.add_argument('--diag');p.add_argument('--out');p.add_argument('--seconds',type=int,default=3000);a=p.parse_args();root=Path(a.root).resolve();mf=Path(a.manifest);tb=Path(a.oracle)
 if a.mode=='freeze':freeze(root,Path(a.pilot),tb,mf)
 elif a.mode=='parity':parity(root,mf,Path(a.diag),Path(a.out))
 else:run(root,mf,tb,Path(a.diag),Path(a.out),a.mode,a.seconds)
