"""Read-only, no Torch/pickle execution: prove BTN4 quantized bytes equal final EMA under pair permutation."""
import hashlib, json, pathlib, pickletools, struct, zipfile, collections
import numpy as np
EXPECTED_EMA='2adf6badde62b7227df50bf4ec81b06734d344b949e7ecfc352cce7c908a84bb'
EXPECTED_BNN='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
def parse(data):
    s=[];m={};M=object()
    def marked():
        i=len(s)-1
        while s[i] is not M: i-=1
        a=s[i+1:];del s[i:];return a
    for o,a,_ in pickletools.genops(data):
        op=o.name
        if op=='PROTO':assert a==2
        elif op=='MARK':s.append(M)
        elif op in ('BINPUT','LONG_BINPUT'):m[a]=s[-1]
        elif op=='BINGET':s.append(m[a])
        elif op in ('BINUNICODE','BININT','BININT1','BININT2','BINFLOAT'):s.append(a)
        elif op=='EMPTY_DICT':s.append({})
        elif op=='EMPTY_TUPLE':s.append(())
        elif op=='NEWFALSE':s.append(False)
        elif op=='TUPLE':s.append(tuple(marked()))
        elif op in ('TUPLE1','TUPLE2','TUPLE3'):
            n=int(op[-1]);t=tuple(s[-n:]);del s[-n:];s.append(t)
        elif op=='GLOBAL':
            assert a in {'torch._utils _rebuild_tensor_v2','torch FloatStorage','collections OrderedDict'};s.append(('GLOBAL',a))
        elif op=='BINPERSID':
            t=s.pop();assert len(t)==5 and t[:2]==('storage',('GLOBAL','torch FloatStorage')) and t[3] in ('cpu','cuda:0');s.append(('storage',t[2],t[4]))
        elif op=='REDUCE':
            args=s.pop();f=s.pop();assert f[0]=='GLOBAL'
            if f[1]=='collections OrderedDict':assert args==();s.append({})
            elif f[1]=='torch._utils _rebuild_tensor_v2':
                assert len(args)==6 and args[0][0]=='storage';s.append(('tensor',args[:4]))
            else:raise ValueError(f)
        elif op=='SETITEMS':
            a=marked();assert len(a)%2==0;s[-1].update(zip(a[::2],a[1::2]))
        elif op=='STOP':assert len(s)==1;return s[0]
        else:raise ValueError(op)
    raise ValueError('no stop')
def decode(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==EXPECTED_EMA
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        name=next(n for n in z.namelist() if n.endswith('/data.pkl'));root=name.rsplit('/',1)[0];meta=parse(z.read(name))
        assert set(meta)=={'model','hidden','step'} and meta['hidden']==768 and meta['step']==12948
        assert z.read(root+'/byteorder')==b'little'
        out={}
        for n,t in meta['model'].items():
            typ,args=t;assert typ=='tensor';sto,off,sz,strides=args;_,sid,count=sto
            raw=z.read(root+'/data/'+sid);assert len(raw)==count*4
            ar=np.frombuffer(raw,dtype='<f4');assert np.all(np.isfinite(ar))
            assert off>=0 and (off+sum((max(0,k-1))*st for k,st in zip(sz,strides)))<count
            out[n]=np.lib.stride_tricks.as_strided(ar[off:],shape=sz,strides=tuple(st*4 for st in strides),writeable=False).copy()
    assert {k:v.shape for k,v in out.items()}=={'ft':(6144,768),'fac':(768,768),'b0':(768,),'w1':(8,16,768),'b1':(8,16),'w2':(8,32,32),'b2':(8,32),'w3':(8,32),'b3':(8,)}
    return out
def main():
    import sys
    p,b=map(pathlib.Path,sys.argv[1:]);m=decode(p)
    raw=b.read_bytes();assert hashlib.sha256(raw).hexdigest()==EXPECTED_BNN
    assert raw[:4]==b'BTN4' and struct.unpack_from('<III',raw,4)==(768,16,32)
    pay=raw[48:];assert raw[16:48]==hashlib.sha256(pay).digest()
    off=0
    def take(dtype,shape):
        nonlocal off
        n=int(np.prod(shape));a=np.frombuffer(pay,dtype=dtype,count=n,offset=off).reshape(shape);off+=a.nbytes;return a
    fw=take('<i2',(6144,768));fb=take('<i2',(768,));f1=take('i1',(8,192,16,4)).transpose(0,2,1,3).reshape(8,16,768)
    w=np.rint(np.clip(m['ft']+np.tile(m['fac'],(8,1)),np.float32(-1.98),np.float32(1.98))*np.float32(255)).astype('<i2')
    b0=np.rint(m['b0']*np.float32(255)).astype('<i2')
    w1=np.rint(np.clip(m['w1'],np.float32(-63/64),np.float32(63/64))*np.float32(64)).astype('i1')
    def key(w,b,t,i):
        j=[i,i+384]
        return hashlib.sha256(w[:,j].tobytes()+b[j].tobytes()+t[:,:,j].tobytes()).digest()
    src=collections.defaultdict(list)
    for i in range(384):src[key(w,b0,w1,i)].append(i)
    p=[]
    for i in range(384):
        k=key(fw,fb,f1,i);assert src[k],f'pair signature mismatch {i}';p.append(src[k].pop())
    assert sorted(p)==list(range(384))
    full=p+[i+384 for i in p]
    assert np.array_equal(w[:,full],fw) and np.array_equal(b0[full],fb) and np.array_equal(w1[:,:,full],f1)
    for n in ('b1','w2','b2','w3','b3'):
        a=take('<f4',m[n].shape);assert a.tobytes()==m[n].astype('<f4').tobytes(),n
    assert off==len(pay)
    # Rebuild exact entire file, not just signatures.
    export=w[:,full].tobytes()+b0[full].tobytes()+w1[:,:,full].reshape(8,16,192,4).transpose(0,2,1,3).tobytes()+b''.join(m[n].astype('<f4').tobytes() for n in ('b1','w2','b2','w3','b3'))
    assert raw==b'BTN4'+struct.pack('<III',768,16,32)+hashlib.sha256(export).digest()+export
    print(json.dumps({'status':'BYTE_EXACT_QUANTIZED_EXPORT_PARITY','size':len(raw),'bnn_sha256':EXPECTED_BNN,'payload_sha256':hashlib.sha256(pay).hexdigest(),'pair_permutation_sha256':hashlib.sha256(np.asarray(p,dtype='<u2').tobytes()).hexdigest(),'pair_count':len(p),'unchanged_pairs':sum(i==j for i,j in enumerate(p)),'limitations':'No Torch runtime, optimizer resume or trainer GPU execution tested; pair-order induction from file, no independent recreation of activity-based sort.'},indent=2))
if __name__=='__main__':main()
