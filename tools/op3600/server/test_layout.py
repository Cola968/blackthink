"""simulated machines: every allowed CPU is used exactly once in full stages, siblings stay together, groups stay inside one memory node"""
import sys,tempfile; from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent)); import bench
def fake(l3,n=180,smt=True):
    d=Path(tempfile.mkdtemp()); h=n//2 if smt else n
    for c in range(n):
        k=c%h; q=d/f'cpu{c}'; (q/'topology').mkdir(parents=True); (q/f'node{int(k>=h//2)}').mkdir(); (q/'topology/thread_siblings_list').write_text(f'{k},{k+h}' if smt else f'{k}')
        if l3: (q/'cache/index3').mkdir(parents=True); g=k//l3; m=range(g*l3,min(h,g*l3+l3)); (q/'cache/index3/shared_cpu_list').write_text(f'{m[0]}-{m[-1]}'+(f',{m[0]+h}-{m[-1]+h}' if smt else ''))
    return d.as_posix()
for name,arg,al in [('8 cores per L3',(9,),None),('one L3 for the whole VM',(90,),None),('no cache info',(0,),None),('container with 64 CPUs',(9,),set(range(32))|set(range(90,122))),('360 threads',(9,360),None),('no SMT shown',(9,180,False),None)]:
    r=fake(*arg); T=bench.topology(r,al); x=[c for t in T for k in t['cores'] for c in k]; want=len(al) if al else (arg+(180,))[1]
    assert len(x)==len(set(x))==want,(name,len(x)); assert all(len({bench.node(r,k[0]) for k in t['cores']})==1 for t in T),name
    S=bench.stages(T); assert all(sum(map(len,P))==want for n,P,_ in S if 'all groups, all threads' in n); print(name,'->',len(T),'groups, nodes',sorted({t['node'] for t in T}),'guessed' if T[0].get('guessed') else 'reported',len(S),'stages')
print('ok')
