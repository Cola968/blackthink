"""Synthetic move ordering semantics, not an actual engine strength experiment."""
import itertools,json,pathlib

def pick(a,i,end):
 best=i
 for j in range(i+1,end):
  if a[j][1]>a[best][1]:best=j
 a[i],a[best]=a[best],a[i]

def eager(a):
 a=list(a)
 for i in range(len(a)):pick(a,i,len(a))
 return a

def staged(a):
 p=[x for x in a if x[2]];t=[x for x in a if not x[2]]
 assert min(x[1] for x in p)>max(x[1] for x in t)
 a=p+t;k=len(p)
 for i in range(len(a)):
  pick(a,i,i+k if k else len(a));k=max(k-1,0)
 return a

def fused_first(a):
 a=list(a);best=0
 # First-index maximum tracked while score is produced. Then original swap is identical.
 for i in range(1,len(a)):
  if a[i][1]>a[best][1]:best=i
 if a:a[0],a[best]=a[best],a[0]
 for i in range(1,len(a)):pick(a,i,len(a))
 return a
sets=[(('A',10,False),('P1',30,True),('B',10,False),('P2',20,True)),(('A',10,False),('B',10,False),('C',8,False),('P1',30,True),('P2',20,True)),(('A',10,False),('B',10,False),('C',10,False),('P1',30,True),('P2',30,True),('P3',20,True))]
rows=[];ex=None
for s in sets:
 n=bad=f=0
 for a in itertools.permutations(s):
  e,p,q=eager(a),staged(a),fused_first(a);n+=1;bad+=e!=p;f+=e!=q
  if e!=p and ex is None:ex={'original':a,'eager':e,'staged':p}
 rows.append({'size':len(s),'cases':n,'strict_dominance_all':True,'staged_diff':bad,'fused_first_diff':f})
assert any(r['staged_diff'] for r in rows) and not any(r['fused_first_diff'] for r in rows)
out={'scope':'synthetic reproduction of existing staged_priority + stable partition and original strict greater swap picker, not proof actual games differed; reference codex/n7-staged-picker-parity-fix-20261221 src/search.cpp Git blob 6e498b0e1af4b0e0b948336e8337cebecb3df746','cases':rows,'counterexample':ex,'conclusion':'Strict cross-band dominance is insufficient; original swap displaces tied low-band moves, while stable partition preserves original tail order. Do not remove the BadCaptOrder=2 guard blindly. Candidate hypothesis: compute first maximum during scoring, then perform identical original swap; preserve future ties. Threat-ordering modifies scores after scoring, so fallback full picker if threat_ordering modifies entries. Not implemented/benchmarked on engine yet.'}
pathlib.Path(__file__).with_name('REPORT.json').write_text(json.dumps(out,indent=2)+'\n');print(rows,ex)
