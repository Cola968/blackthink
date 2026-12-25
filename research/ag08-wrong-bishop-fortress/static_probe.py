"""Lightweight eval-only diagnostic. No search, training, or match."""
import hashlib,json, pathlib, random, re, statistics, subprocess
root=pathlib.Path('.').resolve();out=pathlib.Path(__file__).parent
exe=root/'bt-feature-audit/max/build/blackthink';net=root/'gen17-recovery/gen13-c0.bnn'
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(exe)=='c25055fd7a34a350e1d3a0bb806cfea860b9560f99e62466d0713284b82374bb'
assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
rows=[x.split('\t',1)[1] for x in (out/'fixtures.tsv').read_text().splitlines() if x.startswith('1\t')]
rng=random.Random(92182508);rows=rng.sample(rows,32)
cmds=['uci','setoption name Hash value 1','setoption name Threads value 1',f'setoption name EvalFile value {net}','setoption name EvalMode value nnue','isready']
for fen in rows:cmds += ['position fen '+fen,'d','eval']
cmds+=['quit'];res=subprocess.run([str(exe)],input='\n'.join(cmds)+'\n',text=True,capture_output=True,timeout=10,check=True)
assert 'info string EvalFile loaded: hidden 512' in res.stdout and 'EvalFile rejected' not in res.stdout
returned=re.findall(r'^info string fen (.+)$',res.stdout,re.M);assert returned==rows,(len(returned),len(rows))
values=[int(x) for x in re.findall(r'^info string eval (-?\d+) \(side to move, NNUE\)$',res.stdout,re.M)];assert len(values)==32
v=[abs(x) for x in values];receipt=dict(engine_sha256=sha(exe),net_sha256=sha(net),scope='eval-only, self-constructed theoretical fixtures, no matches',positions=32,seed=92182508,mean_abs_cp=statistics.mean(v),median_abs_cp=statistics.median(v),above_100_cp=sum(x>=100 for x in v),above_300_cp=sum(x>=300 for x in v),rows=[dict(fen=f,nnue_stm_cp=x)for f,x in zip(rows,values)],actual_search_nodes=0)
(out/'static_probe_receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print({k:v for k,v in receipt.items()if k!='rows'})
