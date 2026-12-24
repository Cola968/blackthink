#!/usr/bin/env python3
"""Compare exact existing MAX engine to a statically linked Q3 engine; technical only."""
import hashlib,json,pathlib,re,subprocess
P=pathlib.Path(__file__).resolve().parent;N=P.parent/'gen17-night';R=P.parent/'gen17-recovery'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
original=P.parent/'bt-feature-audit/max/build/blackthink';portable=P/'q3-max-portable';lib=original.parent/'libbt.a';main=original.parent.parent/'src/main.cpp'
assert sha(original)=='c25055fd7a34a350e1d3a0bb806cfea860b9560f99e62466d0713284b82374bb' and sha(portable)=='bf23ec7e6afdf4158c24f68d0a710e08f1f0a2108740eb3d12da6fc5ab0b72ac'
fens=N/'teacher-compare-fens.txt';fs=fens.read_text().splitlines(); assert sha(fens)==json.loads((N/'teacher-compare-report.json').read_text())['fens_sha256']
nets=[R/'gen13-c0.bnn',R/'n7a-mirror-seed1.bnn'];assert [sha(n) for n in nets]==['134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96','1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9']
profile={'Threads':1,'Hash':16,'EvalMode':'nnue','PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1}
def evaluate(e,net,fen):
 cmd=f'setoption name EvalFile value {net}\nposition fen {fen}\neval\nquit\n'
 o=subprocess.run([str(e)],input=cmd,capture_output=True,text=True,timeout=10,check=True).stdout
 vv=[int(x.split()[3]) for x in o.splitlines() if x.startswith('info string eval ') and 'NNUE' in x];assert len(vv)==1
 return vv[0]
def search(e,net):
 p=subprocess.Popen([str(e)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
 def send(s):p.stdin.write(s+'\n');p.stdin.flush()
 def until(s):
  result=[]
  while True:
   l=p.stdout.readline();assert l, 'engine died';result.append(l.strip())
   if l.startswith(s):return result
 try:
  send('uci');until('uciok');send(f'setoption name EvalFile value {net}');until('info string EvalFile loaded')
  for k,v in profile.items():send(f'setoption name {k} value {v}')
  send('setoption name DiagVerifyAcc value 1');send('isready');until('readyok');results=[]
  for fen in fs[::6]:
   send('ucinewgame');send('position fen '+fen);send('go nodes 10000');lines=until('bestmove ')
   info=[x for x in lines if re.search(r'\bdepth \d+',x) and re.search(r'\bnodes \d+',x)][-1]
   m=re.search(r'\bscore (cp|mate) (-?\d+)',info);n=re.search(r'\bnodes (\d+)',info)
   results.append((m.group(1),int(m.group(2)),int(n.group(1)),lines[-1].split()[1]))
  send('accmismatch');assert int(until('info string accmismatch ')[-1].split()[-1])==0
  return results
 finally:send('quit');p.wait(timeout=10)
records=[]
for n in nets:
 a=[evaluate(original,n,f) for f in fs];b=[evaluate(portable,n,f) for f in fs];assert a==b
 x=search(original,n);y=search(portable,n);assert x==y
 records.append({'net_sha256':sha(n),'static_eval_positions':len(a),'fixed_node_search_positions':len(x),'static_mismatch':0,'search_output_mismatch':0,'accumulator_mismatch':0,'eval_values_sha256':hashlib.sha256(json.dumps(a).encode()).hexdigest(),'node_last_info_caveat':'comparison of last completed info, not final nodes'})
out=P/'Q3-PORTABLE-PARITY.json';assert not out.exists();out.write_text(json.dumps({'status':'TECHNICAL_PARITY_PASS_NO_TRAINING_AUTHORIZATION','original_engine_sha256':sha(original),'portable_engine_sha256':sha(portable),'existing_lib_sha256':sha(lib),'main_source_sha256':sha(main),'statically_linked':True,'build_command':'g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -static -I MAX/src MAX/src/main.cpp MAX/build/libbt.a -o q3-max-portable','technical_fens_sha256':sha(fens),'records':records,'note':'Exact existing lib object archive and main source. No source, network, search, training gate or Champion change; final Kaggle runtime smoke still required.'},indent=2,sort_keys=True)+'\n');print(sha(out),records)
