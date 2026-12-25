#!/usr/bin/env python3
"""Private Blackthink reference/control UCI smoke; stdlib only. No games, matches, or networking."""
import argparse,hashlib,json,pathlib,queue,re,subprocess,threading,time,sys
ROOT=pathlib.Path(__file__).resolve().parent
START_LEGAL={f'{c}2{c}{r}' for c in 'abcdefgh' for r in '34'}|{'b1a3','b1c3','g1f3','g1h3'}
sha=lambda p: hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
class Session:
 def __init__(self,exe):
  self.p=subprocess.Popen([str(exe)],cwd=str(exe.parent),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1);self.q=queue.Queue();self.log=[]
  def pump():
   for line in self.p.stdout:self.q.put(line.rstrip('\r\n'))
   self.q.put(None)
  threading.Thread(target=pump,daemon=True).start()
 def send(self,s):self.log.append('> '+s);self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,pred,sec=20):
  end=time.monotonic()+sec;lines=[]
  while True:
   t=end-time.monotonic()
   if t<=0:raise RuntimeError('timeout waiting for UCI')
   line=self.q.get(timeout=t)
   if line is None:raise RuntimeError(f'engine ended before reply, code {self.p.poll()}')
   self.log.append('< '+line);lines.append(line)
   if pred(line):return lines
 def close(self):
  if self.p.poll() is None:self.send('quit')
  try:c=self.p.wait(timeout=10)
  except subprocess.TimeoutExpired:self.p.kill();self.p.wait();raise
  if c!=0:raise RuntimeError(f'engine exit {c}')
  return c

def test(v,engine_root,rebuilt):
 d=(engine_root/v['folder']).resolve();exe=d/('blackthink.exe' if (d/'blackthink.exe').is_file() else 'blackthink');net=d/'blackthink.bnn';assert exe.is_file() and net.is_file();assert sha(net)==v['net_sha256']
 if not rebuilt:assert sha(exe)==v['binary_sha256'],'distributed Linux binary SHA mismatch'
 s=Session(exe)
 try:
  s.send('uci');hand=s.until(lambda l:l=='uciok');assert any(l.startswith('id name Blackthink ') for l in hand),hand
  s.send('isready');initial=s.until(lambda l:l=='readyok');assert not any('WARNING:' in l or 'classical evaluation' in l for l in initial),initial
  s.send('position startpos');s.send('eval');ev=s.until(lambda l:l.startswith('info string eval '));m=re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',ev[-1]);assert m and int(m[1])==v['expected_startpos_nnue_cp'],(v['folder'],ev,v['expected_startpos_nnue_cp'])
  # The extra classical diagnostic follows the first NNUE line. Drain at the next ready barrier.
  for line in (d/'UCI-PROFILE.txt').read_text().splitlines():
   assert line.startswith('setoption name ');name=line.split(' value ',1)[0].split('name ',1)[1];assert any(h.startswith('option name '+name+' type ') for h in hand),name;s.send(line)
  s.send('isready');ready=s.until(lambda l:l=='readyok');assert not any('error' in l.lower() or 'failed' in l.lower() or 'unknown option' in l.lower() or 'WARNING:' in l for l in ready),ready
  s.send('ucinewgame');s.send('position startpos');s.send('eval');again=s.until(lambda l:l.startswith('info string eval '));m2=re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',again[-1]);assert m2 and int(m2[1])==int(m[1]),again
  s.send('go nodes 5000');go=s.until(lambda l:l.startswith('bestmove '),30);move=go[-1].split()[1];assert move in START_LEGAL,(v['folder'],move);assert any(re.search(r'^info depth \d+',x) for x in go),go
  s.send('isready');s.until(lambda l:l=='readyok');code=s.close();result={'folder':v['folder'],'binary_sha256':sha(exe),'net_sha256':sha(net),'uciok':True,'readyok':True,'autoload_nnue_cp':int(m[1]),'explicit_profile_nnue_cp':int(m2[1]),'expected_startpos_cp':v['expected_startpos_nnue_cp'],'bestmove':move,'legal_start_move':True,'exitcode':code,'go_nodes_requested':5000,'handshake':hand,'transcript':s.log};return result
 finally:
  if s.p.poll() is None:s.p.kill();s.p.wait()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engines',type=pathlib.Path,default=ROOT/'engines');p.add_argument('--rebuilt',action='store_true',help='optional newly compiled Windows/Linux binary: compare network hash and exact evaluation, not distributed binary hash');p.add_argument('--variant',help='exact folder name; omit for all five');p.add_argument('--receipt',type=pathlib.Path);a=p.parse_args();v=json.loads((ROOT/'VARIANTS.json').read_text())['variants'];v=[x for x in v if not a.variant or x['folder']==a.variant];assert v,'unknown variant';r=[]
 for x in v:
  a1=test(x,a.engines,a.rebuilt);r.append(a1);print('PASS',a1['folder'],'NNUE',a1['autoload_nnue_cp'],'bestmove',a1['bestmove'],'exit',a1['exitcode'],flush=True)
 s={'status':'TECHNICAL_UCI_SMOKE_PASS','platform':sys.platform,'mode':'rebuilt' if a.rebuilt else 'distributed_linux','count':len(r),'all_legal':all(x['legal_start_move'] for x in r),'results':r,'elo_test':False,'training':False}
 if a.receipt:a.receipt.write_text(json.dumps(s,indent=2,sort_keys=True)+'\n')
 print('SMOKE PASS',len(r),'of',len(v),'no games or Elo result',flush=True)
if __name__=='__main__':main()
