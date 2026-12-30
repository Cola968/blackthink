"""Re-run exact existing20 STATS queries only, capture thread shutdown counters."""
import json,re,subprocess
from pathlib import Path
from verify_night_selfplay import sha
D=Path(__file__).parent.resolve();P=D.parent;H=P.parent.parent/'night/handover-g3';M=P/'diagnostic-manifest.json'
m=json.loads(M.read_text());prior=json.loads((D/'eval-results.json').read_text());exe=D/'blackthink-see-stats';assert sha(exe)==prior['binaries']['STATS']
net=H/'g3-e04.bnn';assert sha(net)=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
mix=m['passer_loss']+m['passer_draw_control']+m['queen_quiet_loss'];rows=[]
for c in mix:
 expected=next(r for r in prior['results'] if r['tag']=='MIX_'+str(c['idx']) and r['arm']=='STATS')
 err=D/f'counter-{c["idx"]}.stderr'
 with err.open('w') as f:
  p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=f,text=True,bufsize=1)
  def send(x):p.stdin.write(x+'\n');p.stdin.flush()
  def read(until):
   out=[]
   for line in p.stdout:
    out.append(line.strip())
    if line.startswith(until):return out
   raise RuntimeError('unexpected EOF')
  send('uci');read('uciok');send('setoption name EvalFile value '+str(net));send('setoption name Threads value 1');send('setoption name Hash value 64');send('isready');read('readyok');send('position startpos moves '+' '.join(c['history']));send('go nodes 200000');out=read('bestmove');send('quit');p.wait(timeout=20);assert p.returncode==0
 tele=next(x for x in out if x.startswith('info string ram72 nodes '))
 n,cp,dep,completed,played,hidden=re.fullmatch(r'info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)',tele).groups()
 assert (int(n),int(cp),int(dep),played,completed==played,int(hidden))==(expected['nodes'],expected['cp_stm'],expected['depth'],expected['played'],expected['aligned'],768)
 vals=[(int(a),int(b)) for a,b in re.findall(r'SEE_STATS calls=(\d+) triggers=(\d+)',err.read_text())];assert vals
 rows.append(dict(case=c['idx'],calls=sum(x[0] for x in vals),triggers=sum(x[1] for x in vals),telemetry=tele));print('DONE',c['idx'],flush=True)
out=dict(queries=len(rows),calls=sum(x['calls'] for x in rows),triggers=sum(x['triggers'] for x in rows),rows=rows)
out['fraction']=out['triggers']/out['calls'];(D/'counter-complete.json').write_text(json.dumps(out,indent=2)+'\n');print({k:v for k,v in out.items() if k!='rows'})
