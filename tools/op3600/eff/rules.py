"""which cheap rule finds the rows where training really makes progress? rows never trained on; start net thr11 (start of all G4 arms), after training G4-D and G4-A. eff/rules.py ev NET TAG | teach K | eval"""
import json,re,subprocess,sys,numpy as np
from pathlib import Path
C=Path(__file__).resolve().parents[1]; F=[f'pack-g4/v{i}.btd' for i in (33,35,36,37,39,40,44,45,46,47)]; a=np.concatenate([np.fromfile(C/f,np.uint8).reshape(-1,32) for f in F]); a=a[np.random.default_rng(78).permutation(len(a))[:20000]]
sys.path.insert(0,str(C/'xl')); T=['ctl768','w1024','w1536','w2048','deep768','atk768']
if sys.argv[1]=='ev':
    P='PNBRQKpnbrqk'
    def fen(r):
        o=int.from_bytes(r[:8].tobytes(),'little'); q=['']*64; j=0
        while o: s=(o&-o).bit_length()-1; q[s]=P[int(r[8+j//2]>>(4*(j%2))&15)]; o&=o-1; j+=1
        return '/'.join(re.sub('1+',lambda m:str(len(m[0])),''.join(x or '1' for x in q[k*8:k*8+8])) for k in range(7,-1,-1))+(' w' if r[27]==0 else ' b')+' - - 0 1'
    x=f'setoption name EvalFile value {(C/sys.argv[2]).as_posix()}\n'+''.join(f'position fen {fen(r)}\neval\n' for r in a)+'quit\n'; o=subprocess.run([str(C/'engines/n13/blackthink.exe')],input=x,capture_output=True,text=True).stdout; v=[int(m) for m in re.findall(r'info string eval (-?\d+)',o)]; assert len(v)==len(a),len(v); np.save(C/f'eff/ev-{sys.argv[3]}.npy',np.array(v)); print('ok',sys.argv[3]); sys.exit()
import torch,xl as X; torch.set_num_threads(1); r=torch.from_numpy(a.copy())
if sys.argv[1]=='teach':
    for k in sys.argv[2:]: z=torch.load(C/f'xl/runs2/{k}/teacher.pt',map_location='cpu',weights_only=True); m=X.make(z['kind']); m.load_state_dict(z['model']); np.save(C/f'eff/te-{k}.npy',X.predict(m,r,1024).numpy()); print('ok',k)
    sys.exit()
t=X.target(r)[0].float().numpy(); S=lambda n:1/(1+np.exp(-np.load(C/f'eff/ev-{n}.npy')/400)); s0,s1,s2=S('thr11'),S('g4d'),S('g4a'); Y=np.array([np.load(C/f'eff/te-{k}.npy') for k in T]); M=Y.mean(0); e0,e1,e2,eM=[(x-t)**2 for x in (s0,s1,s2,M)]; G=(e0-e1); n=len(a); rng=np.random.default_rng(0)
print('error x1000: start',round(1e3*e0.mean(),2),'G4-A',round(1e3*e2.mean(),2),'G4-D',round(1e3*e1.mean(),2),'teacher mean',round(1e3*eM.mean(),2)); w=np.argsort(-e0)[:n//20]; print('worst 5 % of the start net: share start',round(e0[w].sum()/e0.sum(),3),'G4-D',round(e1[w].sum()/e1.sum(),3),'teacher mean',round(eM[w].sum()/eM.sum(),3),'| error start -> G4-D -> teacher',*[round(1e3*x[w].mean(),1) for x in (e0,e1,eM)])
R={'random':rng.random(n),'error of the student':e0,'student error minus teacher error':e0-eM,'student against teacher only':(s0-M)**2,'teacher disagreement':Y.std(0)}
print('share of the total PROGRESS start -> G4-D in the top 10 / 25 % of each rule, and the error left there after training (x1000)')
for k,v in R.items():
    o=np.argsort(-v); q=[]
    for f in (.1,.25): j=o[:int(n*f)]; b=[G[z].sum() for z in (rng.choice(j,len(j)) for _ in range(300))]; q.append(f'{G[j].sum()/G.sum():.2f} +- {1.96*np.std(b)/G.sum():.2f}')
    print(f'{k:36}',q,round(1e3*e1[o[:n//10]].mean(),1))
