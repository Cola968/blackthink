"""Independent 64-pair wall-clock confirmation, one process, per-game durable checkpoints.
No outcome stopping; validate frozen panel and same actual engine/net on every resume.
Resume only after dispatcher proves previous process stopped, don't rerun completed game IDs.
"""
import pathlib,sys,hashlib,math,statistics,json,chess,chess.pgn,chess.engine,random,time,io,os
D=pathlib.Path(__file__).parent.resolve();B=next((D.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines').glob('00*')).resolve();sys.path.insert(0,str(D.parent/'loss'));from analyze import opts
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();binary=D.parent/'corr-trend/blackthink-0';net=B/'blackthink.bnn';assert sha(binary)=='2eccf584fc3b18be572bcf5dd7c01eab38fad4e0473161e2dc2c338a87c83b1a';assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
rows=[l.split('\t')for l in (D/'openings.tsv').read_text().splitlines()];assert len(rows)==len(set(fen for fen,_ in rows))==64;panel=sha(D/'openings.tsv');cfg={'panel_sha256':panel,'base_binary_sha256':sha(binary),'net_sha256':sha(net),'time_control':'3+0.03','base_seconds':3,'increment_seconds':.03,'move_overhead_ms':30,'threads':1,'hash_mb':64,'options':opts,'A':{'CorrHist':0,'CorrHistMode':1},'B':{'CorrHist':1,'CorrHistMode':1},'max_post_opening_plies':300,'scope':'research only; no external Elo or champion, known-excluded opening panel, local sealed unknown'}
plan=D/'PLAN.json'
if plan.exists():assert json.loads(plan.read_text())==cfg
else:plan.write_text(json.dumps(cfg,indent=2)+'\n')
G=D/'games';G.mkdir(exist_ok=True)
def verify_record(rec,i,cw):
 assert rec['pair']==i and rec['candidate_white']==cw and rec['panel_sha256']==panel;pg=chess.pgn.read_game(io.StringIO(rec['pgn']));assert pg and not pg.errors and pg.headers['Result']==rec['result'];b=pg.board();mvs=list(pg.mainline_moves());assert ' '.join(x.uci()for x in mvs[:8])==rows[i][1];clocks={True:3.,False:3.};moves=rec['moves'];assert len(moves)==len(mvs)-8+int(rec['termination']=='TIME_FORFEIT')
 for m in mvs[:8]:assert m in b.legal_moves;b.push(m)
 assert b.fen(en_passant='fen')==rows[i][0]
 for k,r in enumerate(moves):
  side=b.turn;assert r['white']==side and abs(r['clock_before']-clocks[side])<1e-8 and r['elapsed_s']>=0
  if r['elapsed_s']>clocks[side]:assert k==len(moves)-1 and rec['termination']=='TIME_FORFEIT' and r['move'] is None and rec['score']==float(side!=cw);break
  assert r['move']==mvs[k+8].uci();m=chess.Move.from_uci(r['move']);assert m in b.legal_moves;b.push(m);clocks[side]-=r['elapsed_s'];clocks[side]+=.03;assert abs(clocks[side]-r['clock_after'])<1e-8
 else:
  outcome=b.outcome(claim_draw=True)
  if rec['termination']=='PLY_CAP':assert len(moves)==300 and outcome is None and rec['score'] is None
  else:assert outcome and rec['result']==outcome.result() and rec['score']==(.5 if outcome.winner is None else float(outcome.winner==cw))
 return rec
eng=[]
try:
 for arm in (0,1):
  e=chess.engine.SimpleEngine.popen_uci(str(binary),cwd=B);e.configure({**opts,'EvalFile':str(net),'CorrHist':arm,'CorrHistMode':1,'Move Overhead':30});eng.append(e)
 for i,(fen,hist) in enumerate(rows):
  for cw in (True,False):
   path=G/f'{i:03d}-{int(cw)}.json'
   if path.exists():verify_record(json.loads(path.read_text()),i,cw);continue
   b=chess.Board();g=chess.pgn.Game();node=g
   for u in hist.split():m=chess.Move.from_uci(u);node=node.add_variation(m);b.push(m)
   assert b.fen(en_passant='fen')==fen;g.headers.update({'White':'B'if cw else 'A','Black':'A'if cw else 'B','Round':f'{i+1}.{1 if cw else 2}','TimeControl':'3+0.03'})
   token=object();clocks={True:3.,False:3.};moves=[];score=None;term='PLY_CAP';winner=None
   for ply in range(300):
    out=b.outcome(claim_draw=True)
    if out:score=.5 if out.winner is None else float(out.winner==cw);term=out.termination.name;winner=out.winner;break
    side=b.turn;arm=int(side==cw);before=clocks[side];lim=chess.engine.Limit(white_clock=clocks[True],black_clock=clocks[False],white_inc=.03,black_inc=.03)
    t=time.perf_counter_ns();res=eng[arm].play(b,lim,game=token,info=chess.engine.INFO_BASIC);elapsed=(time.perf_counter_ns()-t)/1e9
    if elapsed>before:
     term='TIME_FORFEIT';winner=not side;score=float(winner==cw);moves.append({'white':side,'clock_before':before,'elapsed_s':elapsed,'move':None,'clock_after':None,'nodes_reported_last_completed':res.info.get('nodes')});break
    assert res.move in b.legal_moves;clocks[side]=before-elapsed+.03;moves.append({'white':side,'clock_before':before,'elapsed_s':elapsed,'move':res.move.uci(),'clock_after':clocks[side],'nodes_reported_last_completed':res.info.get('nodes')});node=node.add_variation(res.move);b.push(res.move)
   if term=='PLY_CAP':
    out=b.outcome(claim_draw=True)
    if out:score=.5 if out.winner is None else float(out.winner==cw);term=out.termination.name;winner=out.winner
   g.headers['Result']='*'if score is None else '1/2-1/2'if score==.5 else '1-0'if winner else '0-1';g.headers['Termination']=term;rec={'pair':i,'candidate_white':cw,'panel_sha256':panel,'score':score,'result':g.headers['Result'],'termination':term,'pgn':str(g),'moves':moves};verify_record(rec,i,cw)
   tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(rec,indent=1)+'\n');os.replace(tmp,path);print(i+1,int(cw),rec['result'],term,flush=True)
finally:
 for e in eng:e.quit()
records=[verify_record(json.loads((G/f'{i:03d}-{int(cw)}.json').read_text()),i,cw)for i in range(64)for cw in (True,False)];lo=[];hi=[]
for i in range(0,len(records),2):lo.append(sum(r['score']if r['score']is not None else 0 for r in records[i:i+2])/2);hi.append(sum(r['score']if r['score']is not None else 1 for r in records[i:i+2])/2)
mid=[(a+b)/2 for a,b in zip(lo,hi)];rng=random.Random(202612251606);iks=[rng.choices(range(64),k=64)for _ in range(10000)];cl=sorted(statistics.mean(lo[i]for i in k)for k in iks)[250];ch=sorted(statistics.mean(hi[i]for i in k)for k in iks)[9749];elo=lambda x:400*math.log10(x/(1-x))if 0<x<1 else None
pg=D/'BA.pgn';pg.write_text('\n\n'.join(r['pgn'] for r in records)+'\n');paths={tuple(m.uci()for m in chess.pgn.read_game(io.StringIO(r['pgn'])).mainline_moves())for r in records};report={'scope':cfg['scope'],'time_control':cfg['time_control'],'games':128,'pairs':64,'unique_full_paths':len(paths),'WDL':[sum(r['score']==v for r in records)for v in(1,.5,0)],'caps':sum(r['score']is None for r in records),'time_forfeits_A_B':[sum(r['termination']=='TIME_FORFEIT'and r['score']==v for r in records)for v in(1,0)],'candidate_elo_mid':elo(statistics.mean(mid)),'paired_bootstrap95':[elo(cl),elo(ch)],'panel_sha256':panel,'pgn_sha256':sha(pg),'plan_sha256':sha(plan),'record_sha256':{f.name:sha(f)for f in G.glob('*.json')},'actual_move_elapsed_s':sum(x['elapsed_s']for r in records for x in r['moves'])}
(D/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items()if k!='record_sha256'},flush=True)
