"""error-driven curriculum, experiment E1 (EFFIZIENZ.md). Same rows (arm D of G4), same start net, same 9,700 steps, only the ORDER OF DRAWS differs.
curriculum.py score PACK OUT      student (start net thr11/ema-02) and reference (mean of two teachers) for every row
curriculum.py index OUT ARM       H = random half of the rows, uniform | E = 60 % uniform + 40 % from the 10 % largest errors | L = 60 % uniform + 40 % curriculum
curriculum.py run                 score, three trainings, hands three matches against G4-D to the supervisor (resumable)
Curriculum weight of a row = part of the student's error that the reference does not make (reducible), limited at the 99 % quantile, square root;
 0 if the label looks wrong (student and reference agree within 0.1, label more than 0.25 away); every stratum (men x score) keeps its natural share of draws; at most 3 extra draws per row."""
import glob,json,os,shutil,subprocess,sys,time,numpy as np
from pathlib import Path
C=Path(__file__).resolve().parent; STEPS=int(os.environ.get('CSTEPS','9700')); BATCH=int(os.environ.get('CBATCH','16384')); os.environ.update(THR='1',THRW='192',THRS='4'); T=os.environ.get('CTEACH','w2048,deep768').split(',')
def score(pack,out):
    sys.path[:0]=[str(C),str(C/'xl')]; import torch,train_thr as H,xl as X; assert H.THR==1 and H.TW==192; out=Path(out); out.mkdir(parents=True,exist_ok=True)
    f=sorted(Path(pack).glob('t*.btd')); a=np.concatenate([np.fromfile(x,np.uint8).reshape(-1,32) for x in f]); n=len(a); c=torch.load(C/'train/thr11/ema-02.pt',map_location=X.DEV,weights_only=True); s=H.Net(c['hidden']).to(X.DEV); s.load_state_dict(c['model']); s.eval(); R=[]
    for k in T: z=torch.load(C/f'xl/runs2/{k}/teacher.pt',map_location=X.DEV,weights_only=True); m=X.make(z['kind']).to(X.DEV); m.load_state_dict(z['model']); R.append(m.eval())
    o=np.zeros((n,3),np.float16); t0=time.time()
    with torch.no_grad():
        for i in range(0,n,16384):
            r=torch.from_numpy(a[i:i+16384]).to(X.DEV); *x,_,_=H.decode(r); o[i:i+len(r),0]=torch.sigmoid(s(*x)).float().cpu().numpy(); o[i:i+len(r),1]=(sum(torch.sigmoid(X.run(m,r)) for m in R)/len(R)).cpu().numpy(); o[i:i+len(r),2]=X.target(r)[0].float().cpu().numpy()
            if i//16384%500==499: print(i,round(i/(time.time()-t0)/1e3),'k rows/s',flush=True)
    men=np.zeros(n,np.uint8); P=np.array([bin(i).count('1') for i in range(256)],np.uint8)
    for j in range(8): men+=P[a[:,j]]
    np.save(out/'score.npy',o); np.save(out/'men.npy',men); print('scored',n,'student error x1000',round(1e3*float(((o[:,0].astype('f4')-o[:,2])**2).mean()),3),'reference',round(1e3*float(((o[:,1].astype('f4')-o[:,2])**2).mean()),3),flush=True)
def index(out,arm):
    out=Path(out); o=np.load(out/'score.npy').astype('f4'); men=np.load(out/'men.npy'); n=len(o); D=STEPS*BATCH; rng=np.random.default_rng({'H':11,'E':12,'L':13}[arm]); s,m,t=o.T
    def uniform(rows,k): q=[]; [q.append(rng.permutation(rows)) for _ in range(-(-k//len(rows)))]; return np.concatenate(q)[:k]
    es=(s-t)**2; info={}
    if arm=='H': idx=uniform(np.sort(rng.permutation(n)[:n//2]).astype('i4'),D)
    else:
        k=int(.4*D); base=uniform(np.arange(n,dtype='i4'),D-k)
        if arm=='E': extra=uniform(np.argpartition(-es,n//10)[:n//10].astype('i4'),k)
        else:
            w=np.maximum(es-(m-t)**2,0); w=np.sqrt(np.minimum(w,np.quantile(w,.99))); bad=(abs(s-m)<.1)&(abs((s+m)/2-t)>.25); w[bad]=0; info['labels set aside']=int(bad.sum())
            st=np.digitize(men,(9,15,22,28)).astype('i4')*4+np.digitize(abs(t-.5),(.05,.18,.32)); e=[]
            for g in np.unique(st):
                j=np.flatnonzero(st==g); q=w[j].astype('f8'); want=k*len(j)/n
                if q.sum()==0: e.append(rng.choice(j,int(want))); continue
                p=np.minimum(3,q*(want/q.sum()))
                for _ in range(20): p=np.minimum(3,p*(want/max(p.sum(),1e-9)))   # cap, the rest is spread again
                c=np.floor(p+rng.random(len(j))).astype('i8'); e.append(np.repeat(j,c))
            extra=np.concatenate(e).astype('i4'); info['stratum shares']={int(g):[round(float((st==g).mean()),4),round(float((st[extra]==g).mean()),4)] for g in np.unique(st)}
            if len(extra)<k: extra=np.concatenate([extra,uniform(np.arange(n,dtype='i4'),k-len(extra))])
            extra=rng.permutation(extra)[:k]
        idx=np.concatenate([base,extra]); idx=rng.permutation(idx)
    c=np.bincount(idx,minlength=n); info.update(rows=n,draws=len(idx),never_drawn=float((c==0).mean()),most_draws=int(c.max()),error_of_drawn_rows=round(1e3*float(es[idx].mean()),3),error_of_all=round(1e3*float(es.mean()),3)); assert len(idx)==D and idx.min()>=0 and idx.max()<n
    np.save(out/f'index-{arm}.npy',idx.astype('i4')); (out/f'index-{arm}.json').write_text(json.dumps(info,indent=1)); print(arm,json.dumps(info),flush=True)
def run():
    if not (C/'pack-g4/RELEASED.txt').exists(): sys.exit('NOT RELEASED')
    out=C/'train/cur'; py=sys.executable; pack=C/'pack-g4-D'; go=lambda *a:subprocess.run([py,'-u',*map(str,a)],cwd=C,check=True)
    if not (out/'men.npy').exists(): go(C/'curriculum.py','score',pack,out)
    for a in 'LHE':
        d=C/f'train/cur{a}'; net=C/f'engines/cur{a}.bnn'
        if not net.exists():
            if not (out/f'index-{a}.json').exists(): go(C/'curriculum.py','index',out,a)
            go(C/'train_thr.py','--pack',pack,'--val',C/'pack-g4','--out',d,'--steps',STEPS,'--lr','0.0002','--reg','0.0004','--init',C/'train/thr11/ema-02.pt','--index',out/f'index-{a}.npy'); shutil.copy(d/'latest.bnn',net)
        q=C/f'queue/cpu/0005-cur{a}.json'; g=json.load(open(C/'cfg/thrG4D.json')); g['net']=net.as_posix(); (C/f'cfg/cur{a}.json').write_text(json.dumps(g))
        if not any((C/z/q.name).exists() for z in ('queue/cpu','jobs','done')): b=q.with_suffix('.tmp'); b.write_text(json.dumps(dict(cmd=[py.replace('\\','/'),'-u',(C/'match.py').as_posix(),f'cur{a}-g4D',(C/f'cfg/cur{a}.json').as_posix(),(C/'cfg/thrG4D.json').as_posix(),*'--tc 5+0.05 --conc 12 --games 800 --seed 8403 --book'.split(),(C/'sealed/openings-g4.epd').as_posix()],kind='tc',workers=12,resume=True,env={}),indent=1)); os.replace(b,q)
    print('finished')
if __name__=='__main__': dict(score=lambda:score(*sys.argv[2:4]),index=lambda:index(*sys.argv[2:4]),run=run)[sys.argv[1]]()
