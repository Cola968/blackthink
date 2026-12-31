"""final pack for training: merge_data.py OUT DIR_OR_GLOB... ; exact deduplication (first source wins), holdout check, order kept by source, manifest
sources are given best label first; validation keys are removed from all training files"""
import sys,glob,json,hashlib,numpy as np
from pathlib import Path
import wdl_rule as W
C=Path(__file__).resolve().parent; out=Path(sys.argv[1]); out.mkdir(parents=True); src=sys.argv[2:]
def key(a):
    k=np.zeros((len(a),4),'<u8'); k[:,:3]=a[:,:24].copy().view('<u8').reshape(-1,3); k[:,3]=a[:,27]; h=np.full(len(a),0x9E3779B97F4A7C15,'<u8')
    with np.errstate(over='ignore'):
        for i in range(4): h=(h^k[:,i])*np.uint64(0xBF58476D1CE4E5B9); h^=h>>np.uint64(31); h*=np.uint64(0x94D049BB133111EB); h^=h>>np.uint64(29)
    return h
ex=np.array([list(bytes.fromhex(l.strip())) for l in open(C/'exclude-all.hex')],dtype=np.uint8); e=np.zeros((len(ex),32),np.uint8); e[:,:24]=ex[:,:24]; e[:,27]=ex[:,24]; seen=np.unique(key(e)); man=[]
import os
if any('turbo60-gesperrt' in str(f).replace('\\','/') for f in src) and os.environ.get('TURBO60_COMPARISON')!='1': raise SystemExit('Turbo 60 data is locked (turbo60-gesperrt/GESPERRT.txt): only for the controlled comparison nets, then set TURBO60_COMPARISON=1')
files=[Path(f) for s in src for f in sorted(glob.glob(s))]; files=[f for f in files if f.name[0]=='v']+[f for f in files if f.name[0]!='v']
for i,f in enumerate(files):
    a=np.fromfile(f,dtype=np.uint8); a=a[:len(a)//32*32].reshape(-1,32).copy(); nores=W.mark(a,f); h=key(a); hold=np.isin(h,key(e)).sum(); _,fi=np.unique(h,return_index=True); m=np.zeros(len(a),bool); m[fi]=True; inner=len(a)-m.sum()
    p=np.searchsorted(seen,h).clip(max=len(seen)-1); m&=seen[p]!=h; a=a[m]; seen=np.union1d(seen,h[m])
    if not len(a): print(f.name,'empty, skipped'); continue
    n=('v' if f.name[0]=='v' else 't')+f'{i:02d}.btd'; a.tofile(out/n)
    man.append(dict(file=n,source=str(f.relative_to(C) if f.is_relative_to(C) else f),read=int(len(h)),results_removed=nores,result_known=int(W.known(a).sum()),duplicates_in_file=int(inner),duplicates_or_holdout=int(len(h)-inner-len(a)),holdout_hits=int(hold),written=int(len(a)),sha256=hashlib.sha256((out/n).read_bytes()).hexdigest())); print(man[-1]['source'],man[-1]['read'],'->',man[-1]['written'],'holdout',hold,flush=True)
json.dump(man,open(out/'manifest.json','w'),indent=1); print('train',sum(m['written'] for m in man if m['file'][0]=='t'),'val',sum(m['written'] for m in man if m['file'][0]=='v'))
