import pathlib,sys,hashlib,math,statistics,json,chess,chess.pgn,chess.engine,random
D=pathlib.Path(__file__).parent.resolve(); B=next((D.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines').glob('00*')).resolve();sys.path.insert(0,str(D.parent/'loss'));from analyze import opts
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(B/'blackthink.bnn')=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
rows=[l.split('\t')for l in (D/'openings.tsv').read_text().splitlines()];assert len(rows)==len(set(fen for fen,_ in rows))==64
binary=D.parent/'corr-trend/blackthink-0-actual';assert sha(binary)=='4adbf711273c762c11e862881b05feff3d9ff749c65b0930ac5a52edcc39f8b6';arms={'A':(binary,0),'B':(binary,1)}
def elo(x):return 400*math.log10(x/(1-x)) if 0<x<1 else None
for comparison in ['BA']:
 candidate,control=comparison;eng=[];out=[]
 try:
  for arm in (control,candidate):
   exe,corr=arms[arm];e=chess.engine.SimpleEngine.popen_uci(str(exe),cwd=B);e.configure({**opts,'EvalFile':str(B/'blackthink.bnn'),'CorrHist':corr,'CorrHistMode':1});eng.append(e)
  with (D/(comparison+'.pgn')).open('w')as p,(D/(comparison+'.jsonl')).open('w')as s:
   for i,(fen,hist) in enumerate(rows):
    for cw in (True,False):
     b=chess.Board();g=chess.pgn.Game();node=g
     for u in hist.split():m=chess.Move.from_uci(u);node=node.add_variation(m);b.push(m)
     assert b.fen(en_passant='fen')==fen;token=object();nodes=[0,0];over=0;g.headers.update({'White':candidate if cw else control,'Black':control if cw else candidate,'Round':f'{i+1}.{1 if cw else 2}','NodeLimit':'10000'})
     for ply in range(300):
      if b.outcome(claim_draw=True):break
      arm=int(b.turn==cw);res=eng[arm].play(b,chess.engine.Limit(nodes=10000),game=token,info=chess.engine.INFO_BASIC);assert res.move in b.legal_moves;nn=res.info.get('nodes',0);assert nn>0;nodes[arm]+=nn;over+=int(nn>10000);node=node.add_variation(res.move);b.push(res.move)
     result=b.outcome(claim_draw=True);score=None if result is None else .5 if result.winner is None else float(result.winner==cw);g.headers['Result']=result.result()if result else '*';g.headers['Termination']=result.termination.name if result else 'PLY_CAP';p.write(str(g)+'\n\n');p.flush();rec=dict(pair=i,candidate_white=cw,score=score,result=g.headers['Result'],reason=g.headers['Termination'],plies=b.ply(),actual_nodes=nodes,overruns=over);s.write(json.dumps(rec)+'\n');s.flush();out.append(rec)
    print(comparison,i+1,out[-2]['result'],out[-1]['result'],flush=True)
  lo=[sum(x['score']if x['score']is not None else 0 for x in out[i:i+2])/2 for i in range(0,len(out),2)];hi=[sum(x['score']if x['score']is not None else 1 for x in out[i:i+2])/2 for i in range(0,len(out),2)];mid=[(a+b)/2 for a,b in zip(lo,hi)];rng=random.Random(202612251603);idx=[rng.choices(range(len(lo)),k=len(lo)) for _ in range(10000)];cl=sorted(statistics.mean(lo[i]for i in k)for k in idx)[250];ch=sorted(statistics.mean(hi[i]for i in k)for k in idx)[9749];report={'comparison':comparison,'games':len(out),'pairs':len(lo),'WDL':[sum(r['score']==v for r in out)for v in(1,.5,0)],'caps':sum(r['score']is None for r in out),'actual_nodes':[sum(r['actual_nodes'][i]for r in out)for i in (0,1)],'overruns':sum(r['overruns']for r in out),'elo_mid':elo(statistics.mean(mid)),'censor_pair_bootstrap95':[elo(cl),elo(ch)],'panel_sha256':sha(D/'openings.tsv'),'pgn_sha256':sha(D/(comparison+'.pgn')),'scope':'research screen; independent from E011 opening panel, no external Elo, no training or Champion claim'};(D/(comparison+'-REPORT.json')).write_text(json.dumps(report,indent=2)+'\n');print(report,flush=True)
 finally:
  for e in eng:e.quit()
