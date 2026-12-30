"""every row of every .btd file below gen2-run: result byte, 'decided' marker, score 0. Files with several names (hard links) are read once. No sampling."""
import os,re,json,sys,numpy as np
from multiprocessing import Pool
R=sys.argv[1]
def one(p):
    n=os.path.getsize(p)//32; c=np.zeros(8,np.int64)
    with open(p,'rb') as f:
        while n>0:
            a=np.frombuffer(f.read(min(n,2_000_000)*32),np.uint8); a=a[:len(a)//32*32].reshape(-1,32)
            if not len(a): break
            n-=len(a); w=a[:,26]; d=a[:,31]>>4==12; z=(a[:,24]|a[:,25])==0; c+=[len(a),(w==0).sum(),(w==1).sum(),(w==2).sum(),(w>2).sum(),d.sum(),z.sum(),((w==1)&z).sum()]
    return p,c.tolist()
if __name__=='__main__':
    seen={}
    for d,ds,fs in os.walk(R):
        for x in fs:
            if x.endswith('.btd'):
                p=os.path.join(d,x); s=os.stat(p); seen.setdefault((s.st_dev,s.st_ino) if s.st_ino else p,[]).append(p)
    with Pool(3) as q: O={p:c for p,c in q.imap_unordered(one,[v[0] for v in seen.values()],chunksize=4)}
    json.dump([dict(names=[os.path.relpath(x,R).replace('\\','/') for x in v],counts=O[v[0]]) for v in seen.values()],open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'scan.json'),'w')); print('files',len(seen),'rows',sum(c[0] for c in O.values()))
