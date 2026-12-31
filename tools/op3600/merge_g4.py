"""training pack for G4/G5 from several own sources: full exclusion check, canonical deduplication, sealed holdout and validation split by game.
merge_g4.py OUT SALT [--workers N] [--limit N] name:full|base|val|pol|old:GLOB ...     sources in order of label quality, best first (a position keeps the label of the first source)
full = new data: checked against every digest list (tiers A-E and lists in exclude-extra/); base = training rows with the full check but no split; pol = positions for learning moves only (full check and split, files p*/pv*, which no value trainer reads); val = validation only, full check; old = already filtered corpus: checked against the exact holdout keys and against all sealed/validation rows of this pack
Move files: a .bmv next to an input file (8 bytes per row, src/gen_main.cpp) is written row for row next to every output file.
OUT/t*.btd training, OUT/v*.btd validation (1 % of the games of new sources), OUT/sealed/s*.btd (1 %, never opened before the net is final), OUT/manifest.json"""
import argparse,glob,hashlib,json,re,sys,time,numpy as np
from multiprocessing import Pool
import wdl_rule as W
from pathlib import Path
C=Path(__file__).resolve().parent; sys.path[:0]=[str(C/'handover-57'),str(C/'handover-57/trainer')]
U8=np.uint64; M1,M2=U8(0xBF58476D1CE4E5B9),U8(0x94D049BB133111EB); DG=None
def mix(h): h=(h^(h>>U8(30)))*M1; h=(h^(h>>U8(27)))*M2; return h^(h>>U8(31))
Z=mix(np.arange(1,12*64+2,dtype=U8)*U8(0x9E3779B97F4A7C15))   # own random numbers per piece and square, last one for the side to move
def canon(r):
    """64-bit key, equal for the four symmetric variants (colour flip, file mirror)"""
    n=len(r); bits=np.unpackbits(r[:,:8],axis=1,bitorder='little'); row,sq=np.nonzero(bits); c=bits.sum(1).astype(np.int64); k=np.arange(len(row))-np.repeat(np.cumsum(c)-c,c); nib=r[:,8:24][row,k>>1]; pc=np.where(k&1,nib>>4,nib&15).astype(np.int64); stm=(r[:,27]&1).astype(np.int64); st=np.cumsum(c)-c; best=None
    for flip in (0,1):
        for mir in (0,1):
            p=(pc+6)%12 if flip else pc; s=sq^(56*flip)^(7*mir); h=np.add.reduceat(Z[p*64+s],st); h=mix(h+np.where(stm^flip,Z[-1],U8(0))); best=h if best is None else np.minimum(best,h)
    return best
def lists():
    F=[*sorted((C/'handover-57/exclusion').glob('tier*-positions.u64')),C/'handover-g4/tierD-positions.u64',*sorted((C/'handover-g4').glob('tierD2*.u64')),C/'sealed/tierE-openings.u64',*sorted((C/'exclude-extra').glob('*.u64'))]
    import build_c as B; h=B.raw25(np.frombuffer(bytes.fromhex(re.sub(r'\s','',(C/'exclude-g4.hex').read_text())),np.uint8).reshape(-1,25)); return F,np.unique(np.concatenate([np.fromfile(f,'<u8') for f in F]+[h]))
def game_source(n):
    """rows of one game can lie in several files (kinds r s e w t of one generator run; all files of Ram): the same split for all of them"""
    return 'ram' if n.startswith('ram') else re.sub(r'-[rsewt]-','-',n)
def rows(f):
    """rows of a file; with a move file only as many as both hold (a stopped generator may have written one of them further)"""
    n=Path(f).stat().st_size//32; m=Path(f).with_suffix('.bmv'); return min(n,m.stat().st_size//8) if m.exists() else n
def init(full):
    global DG
    if full: DG=np.load(full,mmap_mode='r')   # one shared sorted list for all workers
def job(a):
    f,i,k,full=a; r=np.fromfile(f,np.uint8,count=k*32,offset=i*32).reshape(-1,32); h=canon(r); ex=np.zeros(len(r),bool)
    if full: import holdout_manifest as H; ex=H.excluded_mask(r,DG)
    return h,ex,r[:,28:32].copy().view('<u4')[:,0]
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('salt'); ap.add_argument('src',nargs='+'); ap.add_argument('--workers',type=int,default=2); ap.add_argument('--limit',type=int,default=0); o=ap.parse_args(); out=Path(o.out); (out/'sealed').mkdir(parents=True); t0=time.time()
    S=[(n,k,sorted(glob.glob(g))) for n,k,g in (s.split(':',2) for s in o.src)]; assert all(f for _,_,f in S),'source without files'; assert __import__('os').environ.get('TURBO60_COMPARISON')=='1' or not any('turbo60-gesperrt' in str(f) for _,_,F_ in S for f in F_),'Turbo 60 data is locked: only for the controlled comparison nets (TURBO60_COMPARISON=1)'; old=np.array([list(bytes.fromhex(l)) for l in (C/'exclude-g4.hex').read_text().split()],np.uint8); e=np.zeros((len(old),32),np.uint8); e[:,:24]=old[:,:24]; e[:,27]=old[:,24]; hold=np.unique(canon(e))
    F=[(n,k,f) for n,k,fs in S for f in fs if Path(f).stat().st_size>=32]; R=[]
    u=out/'digests.npy'; new=any(k!='old' for _,k,_ in F)
    if new: np.save(u,lists()[1])
    with Pool(o.workers,init,(str(u) if new else None,)) as p:
        for n,k,f in F:
            m=rows(f); m=min(m,o.limit) if o.limit else m; x=p.map(job,[(f,i,min(250000,m-i),k!='old') for i in range(0,m,250000)],chunksize=1); h,ex,g=[np.concatenate(z) for z in zip(*x)]; ex|=np.isin(h,hold); tag=int(hashlib.sha256((o.salt+game_source(Path(f).name)).encode()).hexdigest()[:15],16)
            cl=(mix(g.astype(U8)+U8(tag))%U8(100)).astype(np.int8) if k in('full','pol') else np.full(m,1 if k=='val' else 99,np.int8); R.append(dict(n=n,k=k,f=f,h=h,ex=ex,cl=np.where(cl==0,0,np.where(cl==1,1,2)).astype(np.int8))); print(n,Path(f).name,m,'excluded',int(ex.sum()),round(time.time()-t0),'s',flush=True)
    for r in R:   # every move row must belong to its position
        v=Path(r['f']).with_suffix('.bmv')
        if v.exists():
            d=np.fromfile(r['f'],np.uint8,count=len(r['h'])*32).reshape(-1,32); c=(0x5A+d[:,27]).astype(np.uint8)
            for i in range(24): c=(c.astype(np.uint16)*31+d[:,i]).astype(np.uint8)
            z=np.fromfile(v,np.uint8,count=len(d)*8).reshape(-1,8); assert (z[:,6]==c).all() and (z[:,7]==1).all(),('move file does not fit',r['f'])
    H=np.concatenate([r['h'] for r in R]); X=np.concatenate([r['ex'] for r in R]); L=np.concatenate([r['cl'] for r in R]); keep=np.zeros(len(H),bool); part=(H>>U8(60)).astype(np.int8)
    for q in range(16):   # first of each position in the order sealed, validation, training; inside by source order
        i=np.flatnonzero((part==q)&~X); i=i[np.lexsort((i,L[i],H[i]))]; keep[i[np.r_[True,H[i][1:]!=H[i][:-1]]] if len(i) else i]=True
    man=[]; a=0
    for j,r in enumerate(R):
        m=len(r['h']); kp=keep[a:a+m]; a+=m; d=np.fromfile(r['f'],np.uint8,count=m*32).reshape(-1,32); w={}
        nores=W.mark(d,r['f'])   # result byte -> 255 where there is no game result; the search score stays
        mv=Path(r['f']).with_suffix('.bmv'); mv=np.fromfile(mv,np.uint8,count=m*8).reshape(-1,8) if mv.exists() else None
        for c,nm in ((0,'sealed/ps'),(1,'pv'),(2,'p')) if r['k']=='pol' else ((0,'sealed/s'),(1,'v'),(2,'t')):
            z=d[kp&(r['cl']==c)]
            if len(z): p=out/f'{nm}{j:02d}.btd'; z.tofile(p); mv is None or mv[kp&(r['cl']==c)].tofile(p.with_suffix('.bmv')); w[p.relative_to(out).as_posix()]=dict(rows=len(z),result_known=int(W.known(z).sum()),score_zero=int(((z[:,24]|z[:,25])==0).sum()),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        s=d[:,24:26].copy().view('<i2')[:,0]; man.append(dict(source=r['n'],kind=r['k'],file=Path(r['f']).name,input_sha256=hashlib.sha256(Path(r['f']).read_bytes()).hexdigest() if r['k']!='old' else None,read=m,results_removed=nores,excluded=int(r['ex'].sum()),duplicates=int((~kp&~r['ex']).sum()),score_abs_max=int(np.abs(s.astype(int)).max()),written=w)); print(json.dumps({x:y for x,y in man[-1].items() if x!='input_sha256'})[:420],flush=True)
    tot={c:sum(v['rows'] for m in man for k,v in m['written'].items() if k.startswith(c)) for c in ('t','v','sealed','p')}; json.dump(dict(salt=o.salt,exclusion=[dict(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in lists()[0]],totals=tot,sources=man),open(out/'manifest.json','w'),indent=1); print('totals',tot,round(time.time()-t0),'s')
