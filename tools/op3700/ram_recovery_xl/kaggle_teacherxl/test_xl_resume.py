import torch,numpy as np,random,math,hashlib,time,chess,xl,tempfile,pathlib,copy,json
import xl_resume as h
torch.set_num_threads(1)
def pack(b,cp,gid):
 a=bytearray(32); p=sorted(b.piece_map().items());a[:8]=sum(1<<j for j,_ in p).to_bytes(8,'little')
 for j,(_,v) in enumerate(p): a[8+j//2]|=(v.piece_type-1+(0 if v.color else 6))<<(4*(j%2))
 a[24:26]=cp.to_bytes(2,'little',signed=True);a[26]=255;a[27]=int(not b.turn);a[28:32]=gid.to_bytes(4,'little');return list(a)
b=chess.Board(); rows=[]
for j in range(12):
 rows.append(pack(b,(j-6)*55,j+1));b.push(sorted(b.legal_moves,key=lambda m:m.uci())[(j*19+3)%b.legal_moves.count()])
data=torch.tensor(rows,dtype=torch.uint8)
def create(kind):
 torch.manual_seed(1);random.seed(77);np.random.seed(42);m=xl.make(kind,1);o=torch.optim.AdamW(m.parameters(),lr=1e-3,weight_decay=0);return m,o,{k:v.detach().clone() for k,v in m.state_dict().items()}
def identity(kind):
 return dict(config=dict(steps=12,kind=kind,batch=4,micro=2,precision='original CPU BF16 test only',lam=0,seed=1),synthetic_data_sha=hashlib.sha256(data.numpy().tobytes()).hexdigest(),trainer=h.pin(xl.__file__),runtime=dict(torch=str(torch.__version__),device='cpu'))
def permutation(e):
 return torch.randperm(12,generator=torch.Generator().manual_seed(1000+e),dtype=torch.int32)
def ps(p):return hashlib.sha256(p.numpy().tobytes()).hexdigest()
def segment(kind,end,start=0,loaded=None,ck=None):
 m,o,ema=create(kind);pe=-1;tot=torch.zeros(());perm=None
 if loaded is not None:
  c=loaded;m.load_state_dict(c['model']);o.load_state_dict(c['opt']);ema=c['ema'];assert c['step']==start;h.restore_rng(c['rng']);pe=c['pe'];perm=permutation(pe);assert ps(perm)==c['perm_sha'];tot=c['tot']
 tr=[]
 for st in range(start,end):
  e,k=divmod(st,3)
  if e!=pe:perm=permutation(e);pe=e
  r=data[perm[k*4:(k+1)*4].long()];lr=.001*min(1,(st+1)/1000)*(.005+.995*.5*(1+math.cos(math.pi*st/12)))
  for g in o.param_groups:g['lr']=lr
  o.zero_grad(set_to_none=True)
  for q in r.split(2):
   t,w,ok=xl.target(q);l=((torch.sigmoid(xl.run(m,q))-t)**2).sum()/len(r);l.backward();tot+=l.detach()
  torch.nn.utils.clip_grad_norm_(m.parameters(),1.);o.step()
  if (st+1)%10==0:
   with torch.no_grad():torch._foreach_lerp_(list(ema.values()),list(m.state_dict().values()),.01)
  tr.append((perm[k*4:(k+1)*4].tolist(),l.item()))
  if ck and (st+1==3 or st+1==end):
   ck.save(dict(model=m.state_dict(),opt=o.state_dict(),ema=ema,step=st+1,rng=h.rng(),pe=pe,perm_sha=ps(perm),tot=tot))
 return dict(model=m.state_dict(),opt=o.state_dict(),ema=ema,step=end,rng=h.rng(),pe=pe,perm_sha=ps(perm),tot=tot),tr
def equal(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
 if isinstance(a,(list,tuple)):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
 return a==b
def reject(fn):
 try:fn()
 except (RuntimeError,FileNotFoundError,ValueError,BlockingIOError,KeyError):return
 raise AssertionError('unsafe acceptance')
with tempfile.TemporaryDirectory() as z:
 z=pathlib.Path(z)
 for kind in ['graph','tform']:
  t=time.monotonic();a,x=segment(kind,12);id=identity(kind);key=h.digest(id);p=z/kind
  with h.Checkpoints(p,id,key,False) as ck:_,y=segment(kind,7,ck=ck)
  with h.Checkpoints(p,id,key,True) as ck:
   c=ck.load('cpu');zstate,v=segment(kind,12,7,c,ck);assert ck.last==12
  assert equal(a,zstate) and x==y+v; print(kind,'bit-exact model, AdamW, EMA, RNG, per-step order/loss', (p/'checkpoint-000000007.pt').stat().st_size,'bytes at step7',round(time.monotonic()-t,3),'seconds')
  reject(lambda:h.Checkpoints(p,id,key,False))
  bad=copy.deepcopy(id);bad['config']['seed']=99
  reject(lambda:h.Checkpoints(p,bad,key,True))
  # Orphan after last valid generation, must not resume.
  q=p/'checkpoint-000000011.pt';q.write_bytes(b'bad')
  with h.Checkpoints(p,id,key,True) as ck:reject(lambda:ck.load('cpu'))
  q.unlink()
  # Alter pointer without changing file contents.
  q=p/'LATEST.json';old=q.read_bytes();m=json.loads(old);m['sha256']='0'*64;q.write_bytes(h.canonical(m))
  with h.Checkpoints(p,id,key,True) as ck:reject(lambda:ck.load('cpu'))
  q.write_bytes(old)
  with h.Checkpoints(p,id,key,True) as ck:
   ck.load('cpu');reject(lambda:ck.save(dict(step=11)))
  q=p/'checkpoint-000000003.pt';old=q.read_bytes();q.write_bytes(old[:-1])
  with h.Checkpoints(p,id,key,True) as ck:reject(lambda:ck.load('cpu'))
  q.write_bytes(old)
print('PASS: 2 architectures, 12 steps each, chain integrity, orphan, mismatch, new collision, nonmonotone, corrupted prior generation rejected')
