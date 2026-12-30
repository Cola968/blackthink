import subprocess,os,sys,time,json,pathlib,hashlib,statistics,chess
D=pathlib.Path('/tmp/AG03-G3-CLAIM-20261230-v3')
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/handover-g3')
orig=B/'build/blackthink-ram72';cand=D/'blackthink-claim-ram72';net=B/'g3-e04.bnn'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(orig)=='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
assert sha(cand)=='d8cb405cdf43aae335f2ec33141ef2b6e2898d64e427c80225de8aad16696f3f'
assert sha(net)=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
cases=[
 ('start',chess.STARTING_FEN,[]),
 ('middlegame','r2qk2r/ppp2ppp/2npbn2/3Np3/2B1P3/2P2N2/PP3PPP/R1BQ1RK1 w kq - 2 10',[]),
 ('endgame','8/5pk1/6p1/5P2/8/5K2/4R3/7r w - - 0 1',[]),
 ('real-history',chess.STARTING_FEN,['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1','f6g8']),
 ('legal-ep','7k/8/8/3pP3/8/8/8/4K3 w - d6 0 1',[]),
 ('pinned-ep','4r2k/8/8/3pP3/8/8/8/4K3 w - d6 0 1',[]),
 ('castle','r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 4 1',[]),
]
def run(name,fen,moves,arm):
 b=chess.Board(fen)
 for u in moves:b.push_uci(u)
 assert b.is_valid() and not b.is_game_over(claim_draw=False)
 exe=orig if arm=='original'else cand
 p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 lines=[]
 def send(x):p.stdin.write(x+'\n');p.stdin.flush()
 def until(fn):
  while True:
   l=p.stdout.readline()
   if not l:raise RuntimeError('EOF '+str(lines[-5:]))
   l=l.rstrip();lines.append(l)
   if fn(l):return l
 try:
  send('uci');until(lambda l:l=='uciok')
  if arm!='original':
   assert any('option name ClaimDraw type spin default 0 min 0 max 2' in l for l in lines)
   send('setoption name ClaimDraw value '+str({'off':0,'on':1,'server':2}[arm]))
  send('setoption name Threads value 1');send('setoption name Hash value 64');send('setoption name EvalFile value '+str(net))
  send('isready');until(lambda l:l=='readyok')
  send('ucinewgame');send('isready');until(lambda l:l=='readyok')
  send('position fen '+fen+(' moves '+' '.join(moves)if moves else ''))
  t=time.monotonic();send('go nodes 50000');last=until(lambda l:l.startswith('bestmove '));wall=time.monotonic()-t
  raw=[x for x in lines if x.startswith('info string ram72 nodes ')];assert len(raw)==1
  fields=dict(zip(raw[0].split()[3::2],raw[0].split()[4::2]));assert fields['nodes']=='50000' and int(fields['depth'])>0 and int(fields['hidden'])>0
  mv=chess.Move.from_uci(last.split()[1]);assert mv in b.legal_moves and fields['played']==mv.uci()
  complete=[x for x in lines if x.startswith('info depth ')and ' seldepth 'in x and ' pv 'in x];assert complete
  z=complete[-1].split();pv=z[z.index('pv')+1:];q=b.copy()
  for u in pv:q.push_uci(u)
  send('quit');p.wait(timeout=3)
  return {'arm':arm,'name':name,'actual':fields,'completed_pv':pv,'wall_s':wall,'nps':50000/wall,'raw':lines}
 finally:
  if p.poll() is None:p.kill();p.wait()
rows=[]
for i,(name,fen,moves) in enumerate(cases):
 order=['original','off','on','server'] if i%2==0 else ['server','on','off','original']
 rr={a:run(name,fen,moves,a)for a in order};rows.extend(rr.values())
 assert rr['original']['actual']==rr['off']['actual'] and rr['original']['completed_pv']==rr['off']['completed_pv'],(name,rr['original']['actual'],rr['off']['actual'])
 print(name,rr['off']['actual'],rr['on']['actual'],rr['server']['actual'],flush=True)
ratio=[next(r['nps']for r in rows if r['name']==n and r['arm']=='on')/next(r['nps']for r in rows if r['name']==n and r['arm']=='off') for n,_,_ in cases]
server_ratio=[next(r['nps']for r in rows if r['name']==n and r['arm']=='server')/next(r['nps']for r in rows if r['name']==n and r['arm']=='off') for n,_,_ in cases]
out={'server_median_ratio':statistics.median(server_ratio),'server_ratios':server_ratio,'scope':'small shared-host technical preflight only; no Elo','candidate_sha':sha(cand),'original_sha':sha(orig),'net_sha':sha(net),'off_exact':len(cases),'ratios_on_off_nps':ratio,'median_ratio':statistics.median(ratio),'rows':rows}
(D/'technical-preflight.json').write_text(json.dumps(out,indent=2)+'\n');print('OFF parity PASS',len(cases),'median relative NPS',out['median_ratio'],'server median',out['server_median_ratio'],'raw SHA',sha(D/'technical-preflight.json'))
