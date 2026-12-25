import hashlib,struct,pathlib,json,subprocess,chess,numpy as np
root=pathlib.Path(__file__).parent
exe=(root.parent/'BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink').resolve()
base=(exe.parent/'blackthink.bnn').read_bytes()
expected={'norm-s1':'88fd4fabd0adf1eadba4096dc7399dfe59f4107aa9903c1297cc0e486e2eb097','norm-s2':'3725606b7c2491708c2c1c36b7a6d5ce62b8dcb6c93326cae287e769acb22a45'}
def parse(d):
 assert len(d)==6309024 and d[:4]==b'BTNN'
 assert struct.unpack_from('<11IQ',d,4)==(2,2,2,6144,512,8,1,255,64,400,1,6308896)
 assert hashlib.sha256(d[:56]+d[88:120]+d[128:]).digest()==d[56:88]
 assert d[120:128]==bytes(8)
 o=128; out={}
 for name,n,t in [('l0w',6144*512,'<i2'),('l0b',512,'<i2'),('l1w',8192,'<i2'),('l1b',8,'<i4')]:
  a=np.frombuffer(d,dtype=t,count=n,offset=o);o+=a.nbytes;out[name]=a.astype(np.int64)
 assert o==len(d)
 return out
b=parse(base);out={}
opts='\n'.join('setoption name '+x.replace('=',' value ') for x in ['Hash=64','Threads=1','PawnHist=1','ContHist=1','CaptHist=1','BadCaptOrder=2','IIR=1','TTEval=2','Razor=1','LmrAdapt=1','LmrHist=1','HistPrune=1','FutLmr=1'])
for n,h in expected.items():
 f=(root/'raw'/f'{n}.bnn').resolve();d=f.read_bytes();assert hashlib.sha256(d).hexdigest()==h
 weights=parse(d);delta={}
 for k,y in weights.items():
  delta[k]={'n':len(y),'changed':int((y!=b[k]).sum()),'positive':int((y>b[k]).sum()),'negative':int((y<b[k]).sum())}
 p=subprocess.Popen([str(exe)],cwd=exe.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 def send(s):p.stdin.write(s+'\n');p.stdin.flush()
 logs=[]
 def until(term):
  while True:
   line=p.stdout.readline()
   if not line:raise RuntimeError('EOF '+term)
   logs.append(line)
   if line.startswith(term):return line.strip()
 send('uci');until('uciok')
 send('setoption name EvalFile value '+str(f));send(opts);send('isready');until('readyok')
 send('position startpos');send('go nodes 5000');best=until('bestmove').split()[1]
 assert chess.Move.from_uci(best) in chess.Board().legal_moves
 send('quit');assert p.wait(timeout=10)==0
 (root/f'{n}-SMOKE.log').write_text(''.join(logs))
 out[n]={'sha256':h,'git_blob':hashlib.sha1(b'blob '+str(len(d)).encode()+b'\0'+d).hexdigest(),'internal_checksum':d[56:88].hex(),'byte_count':len(d),'layer_deltas_vs_gen13':delta,'legal_bestmove':best,'exit':0,'status':'RESEARCH_ONLY_QUARANTINE','training_authorized':False}
(root/'NET-RECEIPT.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
