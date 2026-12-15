"""NumPy-free-of-PyTorch independent BTNN/BTDATA reference for exported weights.
The FEN parser and board-to-BTDATA encoding deliberately do not call engine code.
The feature mapping/quantisation constants implement the published trainer contract.
"""
import argparse, csv, hashlib, json, struct
from collections import Counter
from pathlib import Path
import numpy as np

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

def pieces_from_fen(fen):
    rows,turn,*_=fen.split()
    if turn not in ('w','b'): raise ValueError(fen)
    pp=[]
    ranks=rows.split('/')
    if len(ranks)!=8: raise ValueError(fen)
    for rank,row in zip(range(7,-1,-1),ranks):
        file=0
        for c in row:
            if c in '12345678': file+=int(c)
            elif c.lower() in 'pnbrqk':
                pp.append((8*rank+file,0 if c.isupper() else 1,'pnbrqk'.index(c.lower())))
                file+=1
            else: raise ValueError(fen)
        if file!=8: raise ValueError(fen)
    if not 2<=len(pp)<=32 or sorted(c for _,c,t in pp if t==5)!=[0,1]: raise ValueError(fen)
    return sorted(pp), int(turn=='b')

def pack_fen(fen,score=0,wdl=255,game=0):
    pp,stm=pieces_from_fen(fen)
    occ=sum(1<<sq for sq,_,_ in pp); nib=bytearray(16)
    for k,(_,c,t) in enumerate(pp): nib[k//2]|=(6*c+t)<<(4*(k%2))
    return struct.pack('<Q16shBBI',occ,bytes(nib),score,wdl,stm,game)

def key_record(record):
    return record[:24]+record[27:28]

def unpack_record(rec):
    occ,nib,score,wdl,stm,game=struct.unpack('<Q16shBBI',rec)
    pp=[]
    for k,sq in enumerate(i for i in range(64) if occ>>i&1):
        p=(nib[k//2]>>(4*(k%2)))&15
        if p>=12:raise ValueError('bad piece code')
        pp.append((sq,p//6,p%6))
    if stm>1 or not 2<=len(pp)<=32 or sorted(c for _,c,t in pp if t==5)!=[0,1]:raise ValueError('invalid record')
    return pp,stm,score,wdl,game

class Net:
    def __init__(self,path):
        data=Path(path).read_bytes()
        magic,ver,arch,fset,nf,h,nb,act,qa,qb,scale,scheme,plen=struct.unpack_from('<4sIIIIIIIiiiIQ',data)
        assert magic==b'BTNN' and (ver,arch,fset,nf) in ((1,1,1,768),(2,2,2,6144))
        assert (nb,act,qa,qb,scale)==(8,1,255,64,400) and scheme in ((0,) if arch==1 else (0,1))
        assert h%16==0 and plen==(2*nf+34)*h+32 and len(data)==128+plen
        assert data[120:128]==bytes(8) and hashlib.sha256(data[:56]+data[88:120]+data[128:]).digest()==data[56:88]
        self.h=h;self.arch=arch;self.scheme=scheme
        o=128
        self.w0=np.frombuffer(data,'<i2',nf*h,o).astype(np.int64).reshape(nf,h);o+=nf*h*2
        self.b0=np.frombuffer(data,'<i2',h,o).astype(np.int64);o+=h*2
        self.w1=np.frombuffer(data,'<i2',16*h,o).astype(np.int64).reshape(8,2*h);o+=16*h*2
        self.b1=np.frombuffer(data,'<i4',8,o).astype(np.int64)
        self.meta={'sha256':hashlib.sha256(data).hexdigest(),'header_checksum':data[56:88].hex(),'pack_manifest_sha256':data[88:120].hex(),
            'hidden':h,'arch':arch,'scheme':scheme,'max_w0':int(np.abs(self.w0).max()),'max_b0':int(np.abs(self.b0).max()),'max_w1':int(np.abs(self.w1).max()),
            'worst_acc_bound':int((np.abs(self.b0)+40*np.abs(self.w0).max(axis=0)).max())}
        assert self.meta['worst_acc_bound']<=32767 and self.meta['max_w1']<=128
    def accumulators(self,pp,stm):
        a=[]
        for perspective in (stm,1-stm):
            orient=lambda sq: sq if perspective==0 else sq^56
            king=orient(next(sq for sq,c,t in pp if c==perspective and t==5))
            kb=(king//16)*2 + (king%8)//4 if self.arch==2 else 0
            inds=[kb*768+(c!=perspective)*384+t*64+orient(sq) for sq,c,t in pp]
            a.append(self.b0+self.w0[inds].sum(axis=0))
        return np.concatenate(a)
    def eval_board(self,pp,stm):
        b=min(7,sum([0,3,3,5,9,0][t] for _,_,t in pp)//8) if self.scheme else min(7,(len(pp)-2)//4)
        a=self.accumulators(pp,stm)
        c=np.clip(a,0,255)
        total=(int(np.dot(c*c,self.w1[b]))+int(self.b1[b]))*400
        v=(abs(total)//(255*255*64))*(1 if total>=0 else -1)
        return max(-20000,min(20000,v)),a,b
    def eval_fen(self,fen): return self.eval_board(*pieces_from_fen(fen))[0]

def audit(net_path, probe, out):
    net=Net(net_path)
    counts=Counter(); saturation=Counter(); buckets=Counter(); mismatches=[]; sym=0
    selected=[]
    for r in csv.DictReader(open(probe),delimiter='\t'):
        pp,stm,_,_,_=unpack_record(pack_fen(r['fen']))
        v,a,b=net.eval_board(pp,stm)
        values=[int(r[k]) for k in ('score','scalar','avx2','refresh')]
        counts[r['kind']]+=1; buckets[b]+=1
        saturation.update({'total':len(a),'nonpositive':int((a<=0).sum()),'saturated':int((a>=255).sum())})
        if any(z!=v for z in values) or r['acc_ok']!='1':
            mismatches.append({**r,'independent':v})
        mirrored=[(sq^56,1-c,t) for sq,c,t in pp]
        if net.eval_board(mirrored,1-stm)[0]!=v:sym+=1
        if r['kind']=='root' and r['idx'].startswith('special'):selected.append({**r,'python':v})
    n=sum(counts.values())
    result={'network':net.meta,'records':n,'by_kind':dict(counts),'bucket_counts':dict(buckets),'mismatch_count':len(mismatches),
            'mirror_mismatches':sym,'saturation_fractions':{k:saturation[k]/saturation['total'] for k in ('nonpositive','saturated')},
            'sample_special_roots':selected,'trace_sha256':sha(probe),'mismatch_examples':mismatches[:10]}
    Path(out).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('sample_special_roots','mismatch_examples')},indent=2))
    return 1 if mismatches or sym else 0

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('net');p.add_argument('probe');p.add_argument('out');a=p.parse_args()
    raise SystemExit(audit(a.net,a.probe,a.out))
