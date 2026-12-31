"""last gate before training: verify_pack.py PACK DIGESTS.npy   every row of PACK/t*.btd against all digest lists; prints the hits per file, exit code 1 if a new source has any. Old corpus files are reported separately (known residual risk, see G4-G5-PLAN.md)"""
import glob,os,sys,json,numpy as np
from multiprocessing import Pool
import merge_g4 as M
def job(a):
    import holdout_manifest as H; f,i=a; r=np.fromfile(f,np.uint8,count=1_000_000*32,offset=i*32).reshape(-1,32); return f,len(r),int(H.excluded_mask(r,M.DG).sum())
if __name__=='__main__':
    F=sorted(glob.glob(sys.argv[1]+'/t*.btd')+glob.glob(sys.argv[1]+'/p*.btd')); assert F and all(os.path.getsize(f)>=32 and os.path.getsize(f)%32==0 for f in F),'no files, or empty or cut files'; T=[(f,i) for f in F for i in range(0,os.path.getsize(f)//32,1_000_000)]; S={}; assert len(np.load(sys.argv[2],mmap_mode='r'))>=len(M.lists()[1])
    with Pool(int(os.environ.get('WORKERS','2')),M.init,(sys.argv[2],)) as p:
        for f,n,k in p.imap_unordered(job,T): a=S.setdefault(os.path.basename(f),[0,0]); a[0]+=n; a[1]+=k
    print(json.dumps(S,indent=0)); h=sum(k for _,k in S.values()); print('rows',sum(n for n,_ in S.values()),'protected',h); sys.exit(h>0)
