import csv,statistics,random,pathlib
D=pathlib.Path(__file__).parent
def read(p):return list(csv.DictReader(open(p),delimiter='\t'))
def compare(a,b):return all({k:v for k,v in x.items() if k not in ('ns','hits')}=={k:v for k,v in y.items() if k not in ('ns','hits')} for x,y in zip(a,b)) and len(a)==len(b)==12
for mode in ('classical','synthetic'):
 ratios=[]; base_nps=[]; cand_nps=[]
 for i in range(1,8):
  a,b=(read(D/f'{mode}-{i}-{arm}.tsv') for arm in ('max','reuse'))
  assert compare(a,b),f'parity mismatch {mode} {i}'
  nps=lambda rows:sum(int(r['nodes']) for r in rows)*1e9/sum(int(r['ns']) for r in rows)
  an,bn=nps(a),nps(b);base_nps.append(an);cand_nps.append(bn);ratios.append(bn/an)
  print(f'{mode} pair={i} max_nps={an:.0f} reuse_nps={bn:.0f} change_pct={(bn/an-1)*100:.2f}')
 act=read(D/f'{mode}-activation.tsv');assert compare(act,a),'activation parity'
 n=sum(int(r['nodes']) for r in act);hits=sum(int(r['hits']) for r in act)
 r=random.Random(2026122306)
 boot=sorted(statistics.median(r.choices(ratios,k=7)) for j in range(100000))
 med=statistics.median(ratios)
 print(f'{mode} aggregate: paired_median_change={(med-1)*100:.3f}% percentile_bootstrap95=[{(boot[2499]-1)*100:.3f}%,{(boot[97499]-1)*100:.3f}%]; median max NPS={statistics.median(base_nps):.0f} reuse NPS={statistics.median(cand_nps):.0f}; activation={hits} hits/{n} nodes; 7*12/12 parity all.')
