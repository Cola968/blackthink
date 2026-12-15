"""Read-only, restricted tensor-only parser for own PyTorch FloatStorage ZIP checkpoints.
No arbitrary pickle globals or PyTorch required; supports only contiguous float32 tensors
with _rebuild_tensor_v2, OrderedDict and plain metadata used by these checkpoints.
Independent NumPy forward of original plain weights and rounded QAT training grid.
"""
import argparse, csv, io, json, pickle, zipfile
from collections import OrderedDict, Counter
from pathlib import Path
import numpy as np
from n6_training_reference import Net,pieces_from_fen,sha

class FloatStorage: pass

def rebuild(storage, offset, shape, stride, requires_grad, hooks):
    if not isinstance(storage,np.ndarray) or storage.dtype!=np.dtype('<f4'):
        raise ValueError('only little-endian float32 storage')
    if not isinstance(shape,tuple) or not isinstance(stride,tuple) or len(shape)!=len(stride):
        raise ValueError('invalid tensor shape/stride')
    n=1
    for d,s in zip(reversed(shape),reversed(stride)):
        if not isinstance(d,int) or d<0 or s!=n:raise ValueError('noncontiguous checkpoint tensor')
        n*=d
    if not isinstance(offset,int) or offset<0 or offset+n>len(storage):raise ValueError('storage range')
    return storage[offset:offset+n].reshape(shape)

class Reader(pickle.Unpickler):
    def __init__(self,z,prefix,metadata):
        super().__init__(io.BytesIO(metadata));self.z=z;self.prefix=prefix;self.cache={}
    def find_class(self,module,name):
        allowed={('collections','OrderedDict'):OrderedDict,
                 ('torch','FloatStorage'):FloatStorage,
                 ('torch._utils','_rebuild_tensor_v2'):rebuild}
        if (module,name) not in allowed:raise pickle.UnpicklingError('unsupported global '+module+'.'+name)
        return allowed[module,name]
    def persistent_load(self,ident):
        if not isinstance(ident,tuple) or len(ident)!=5:raise pickle.UnpicklingError('unsupported storage descriptor')
        kind,typ,key,loc,size=ident
        if kind!='storage' or typ is not FloatStorage or not isinstance(key,str) or not key.isdecimal() or not isinstance(size,int) or not 0<=size<=20_000_000:raise pickle.UnpicklingError('unsupported storage')
        if key in self.cache:
            a=self.cache[key]
            if len(a)!=size:raise ValueError('inconsistent storage length')
            return a
        member=self.prefix+'data/'+key
        if self.z.getinfo(member).file_size!=size*4:raise ValueError('incorrect storage byte count')
        a=np.frombuffer(self.z.read(member),dtype='<f4')
        self.cache[key]=a
        return a

def read_checkpoint(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(set(names))!=len(names):raise ValueError('duplicate zip member')
        pick=[n for n in names if n.endswith('/data.pkl')]
        if len(pick)!=1:raise ValueError('unknown checkpoint layout')
        prefix=pick[0][:-len('data.pkl')]
        if z.read(prefix+'byteorder')!=b'little' or z.getinfo(pick[0]).file_size>1_000_000:raise ValueError('unsupported checkpoint')
        state=Reader(z,prefix,z.read(pick[0])).load()
    if not isinstance(state,dict) or 'model' not in state or 'config' not in state:raise ValueError('missing model/config')
    return state

class FloatModel:
    def __init__(self,state,net):
        sd=state['model'];cfg=state['config'];h=net.h
        if set(sd)!={'ft.weight','b0','w1','b1'}:raise ValueError('unexpected model fields')
        if cfg['hidden']!=h or cfg['arch']!=f'BT-A{net.arch}' or cfg['bucket_scheme']!=net.scheme or cfg['pack_manifest_sha256']!=net.meta['pack_manifest_sha256'] or cfg.get('residual',False):raise ValueError('model/config does not match BTNN')
        nf=net.w0.shape[0]
        if sd['ft.weight'].shape!=(nf+1,h) or sd['b0'].shape!=(h,) or sd['w1'].shape!=(8,2*h) or sd['b1'].shape!=(8,):raise ValueError('unexpected shapes')
        if np.any(sd['ft.weight'][-1]):raise ValueError('nonzero padding')
        self.plain=[sd['ft.weight'][:-1],sd['b0'],sd['w1'],sd['b1']]
        if not all(np.isfinite(w).all() for w in self.plain):raise ValueError('non-finite checkpoint')
        self.scales=[255,255,64,255*255*64]
        self.q=[np.rint(a.astype(np.float64)*s).astype(np.int64) for a,s in zip(self.plain,self.scales)]
        self.grid=[q.astype(np.float32)/np.float32(s) for q,s in zip(self.q,self.scales)]
        self.net=net
    def export_diff(self):
        return {k:int(np.count_nonzero(a!=b)) for k,a,b in zip(('w0','b0','w1','b1'),self.q,(self.net.w0,self.net.b0,self.net.w1,self.net.b1))}
    def evaluate(self,pp,stm,mode):
        arrays=self.plain if mode=='plain' else self.grid
        w0,b0,w1,b1=arrays
        bits=[]
        for perspective in (stm,1-stm):
            orient=lambda sq:sq if perspective==0 else sq^56
            ks=orient(next(sq for sq,c,t in pp if c==perspective and t==5))
            kb=ks//16*2+(ks%8)//4 if self.net.arch==2 else 0
            inds=[kb*768+(c!=perspective)*384+t*64+orient(sq) for sq,c,t in pp]
            bits.append(np.clip(w0[inds].sum(axis=0,dtype=np.float32)+b0,0,1)**2)
        b=min(7,sum([0,3,3,5,9,0][t] for _,_,t in pp)//8) if self.net.scheme else min(7,(len(pp)-2)//4)
        val=np.sum(np.concatenate(bits)*w1[b],dtype=np.float32)+b1[b]
        return float(np.clip(np.float64(val)*400,-20000,20000))

def describe(a):
    x=np.abs(np.array(a,dtype=np.float64));return {'n':len(x),'mean_abs_cp':float(x.mean()),'max_abs_cp':float(x.max()),'p99_abs_cp':float(np.quantile(x,.99))}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--best',required=True,type=Path);p.add_argument('--final',required=True,type=Path);p.add_argument('--config',required=True,type=Path);p.add_argument('--net',required=True,type=Path);p.add_argument('--probe',required=True,type=Path);p.add_argument('--pairs',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    best=read_checkpoint(a.best);last=read_checkpoint(a.final);cfg=json.loads(a.config.read_text())
    if best['config']!=cfg or last['config']!=cfg:raise ValueError('checkpoint config mismatch')
    net=Net(a.net);model=FloatModel(best,net);final=FloatModel(last,net)
    best_final={k:int(np.count_nonzero(best['model'][k]!=last['model'][k])) for k in best['model']}
    diff=model.export_diff()
    if any(diff.values()):raise ValueError('exported arrays differ from best.pt round-to-even grids: '+str(diff))
    probes=[];by={};cache={}
    for r in csv.DictReader(a.probe.open(),delimiter='\t'):
        fen=r['fen']
        if fen not in cache:
            pp,stm=pieces_from_fen(fen)
            cache[fen]=(model.evaluate(pp,stm,'plain'),model.evaluate(pp,stm,'grid'),net.eval_fen(fen))
        fl,gr,it=cache[fen]
        if it!=int(r['score']):raise ValueError('C++ mismatch')
        z={'idx':r['idx'],'kind':r['kind'],'move':r['move'],'plain':fl,'grid':gr,'integer':it}
        probes.append(z)
        if r['kind']=='child':by[r['idx'],r['move']]=z
    groups={}
    pair_rows=[]
    for r in csv.DictReader(a.pairs.open(),delimiter='\t'):
        good,bad=by[r['idx'],r['good']],by[r['idx'],r['bad']]
        gaps={k:bad[k]-good[k] for k in ('plain','grid','integer')}
        pair_rows.append({'idx':r['idx'],'group':r['gross_net'],'good':r['good'],'bad':r['bad'],'judge_gap_cp':int(r['judge_gap_cp']),
                          **gaps,'plain_to_grid_sign_flip':bool(np.sign(gaps['plain'])!=np.sign(gaps['grid'])),'grid_to_integer_sign_flip':bool(np.sign(gaps['grid'])!=np.sign(gaps['integer']))})
    for group in ('H512','H256'):
        x=[r for r in pair_rows if r['group']==group]
        groups[group]={k:{'correct':sum(r[k]>0 for r in x),'wrong':sum(r[k]<0 for r in x),'ties':sum(r[k]==0 for r in x),'median_gap_cp':float(np.median([r[k] for r in x]))} for k in ('plain','grid','integer')}
        groups[group]['plain_to_grid_sign_flips']=[r['idx'] for r in x if r['plain_to_grid_sign_flip']]
        groups[group]['grid_to_integer_sign_flips']=[r['idx'] for r in x if r['grid_to_integer_sign_flip']]
    # Ranking changes across all 504 root child lists (not every alternate is adjudicated).
    roots={}
    for r in probes:
        if r['kind']=='child' and r['idx'].isdigit():roots.setdefault(r['idx'],[]).append(r)
    top_changes=[]
    for i,rs in roots.items():
        tops={k:sorted(r['move'] for r in rs if r[k]==min(x[k] for x in rs)) for k in ('plain','grid','integer')}
        if not set(tops['plain'])&set(tops['grid']):top_changes.append(i)
    result={'hashes':{'best':sha(a.best),'final':sha(a.final),'net':net.meta['sha256'],'probe':sha(a.probe)},'best_step':best['step'],'final_step':last['step'],'best_val_loss':best['val_loss'],'qat':cfg['qat'],
       'export_mismatches':diff,'best_vs_final_float_weight_mismatches':best_final,'final_export_mismatches':final.export_diff(),
       'records':len(probes),'unique_fens':len(cache),'plain_vs_integer':describe([r['plain']-r['integer'] for r in probes]),'grid_vs_integer':describe([r['grid']-r['integer'] for r in probes]),
       'groups':groups,'pair_rows':pair_rows,'root_top_ranking_changes_plain_vs_grid':len(top_changes),'root_child_lists':len(roots),'top_changed_indices':top_changes}
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('pair_rows','top_changed_indices')},indent=2))
    if result['grid_vs_integer']['max_abs_cp']>1.1:raise SystemExit('QAT-grid fidelity failed')
if __name__=='__main__':main()
