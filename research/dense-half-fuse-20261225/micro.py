import subprocess,pathlib,json,random,statistics
P=pathlib.Path('.').resolve();net=P.parents[1]/'gen17-recovery/gen13-c0.bnn';rng=random.Random(202612251902);orders=['ABBA','BAAB','AA'];seq=[]
for _ in range(3):
 rng.shuffle(orders)
 for b in orders:
  for a in b:
   x=subprocess.run([str(P/'build'/('kernel-'+a)),str(net)],capture_output=True,text=True,check=True,timeout=60).stdout.split();assert x[0]=='PARITY';seq.append(dict(arm=a,block=b,parity=x[:4],cpu=int(x[4]),wall=int(x[5])))
assert all(x['parity']==seq[0]['parity']for x in seq)
out={'parity':seq[0]['parity'],'seq':seq,'median_cpu_delta_pct':100*(statistics.median(x['cpu']for x in seq if x['arm']=='A'and x['block']!='AA')/statistics.median(x['cpu']for x in seq if x['arm']=='B')-1)}
(P/'MICRO-REPORT.json').write_text(json.dumps(out,indent=2)+'\n');print(out['median_cpu_delta_pct'],out['parity'],flush=True)
