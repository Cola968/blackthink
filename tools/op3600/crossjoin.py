"""exact overlap of a list of digests with the real rows of a pack (train, validation, sealed), per digest. crossjoin.py PACK OUT.json LIST.b64|LIST.u64 ..."""
import base64,glob,hashlib,json,os,sys,numpy as np
import merge_g4 as M, holdout_manifest as H
pack,out,L=sys.argv[1],sys.argv[2],sys.argv[3:]
D={os.path.basename(f):np.unique(np.frombuffer(base64.b64decode(open(f).read()) if f.endswith('b64') else open(f,'rb').read(),'<u8')) for f in L}; U=np.unique(np.concatenate(list(D.values())))
fn=lambda r: H.canon_digests(*H.record_boards(r))
t=glob.glob(pack+'/t*.btd')[0]; x=np.fromfile(t,np.uint8,count=20000*32).reshape(-1,32); d=np.asarray(fn(x)).astype('<u8'); s=np.unique(d[:50]); assert H.excluded_mask(x,s)[:50].all() and np.array_equal(H.excluded_mask(x,s),np.isin(d,s)),'positive control failed'
R={}; n={}
for k,g in (('train','t*.btd'),('validation','v*.btd'),('sealed','sealed/*.btd')):
    h=[np.zeros(0,'<u8')]; c=0
    for f in sorted(glob.glob(f'{pack}/{g}')):
        for i in range(0,os.path.getsize(f)//32,500_000): r=np.fromfile(f,np.uint8,count=500_000*32,offset=i*32).reshape(-1,32); d=np.asarray(fn(r)).astype('<u8'); h.append(np.unique(d[np.isin(d,U)])); c+=len(r)
    R[k]=np.unique(np.concatenate(h)); n[k]=c; print(k,c,len(R[k]),flush=True)
o=dict(pack_manifest_sha=hashlib.sha256(open(pack+'/manifest.json','rb').read()).hexdigest(),rows=n,lists={a:dict(digests=len(b),sha=hashlib.sha256(b.tobytes()).hexdigest(),**{k:[f'{int(v):016x}' for v in b[np.isin(b,R[k])]] for k in R}) for a,b in D.items()})
json.dump(o,open(out,'w'),indent=1); print('OK',{a:{k:len(b[k]) for k in R} for a,b in o['lists'].items()})
