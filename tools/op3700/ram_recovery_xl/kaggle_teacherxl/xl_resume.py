"""Research-only checkpoint helper; no GPU launch or model training on import."""
import hashlib,json,os,pathlib,random,fcntl
import numpy as np,torch
SCHEMA='BLACKTHINK-XL-RESUME-v1'
def need(ok,msg):
 if not ok: raise RuntimeError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(p):
 h=hashlib.sha256();p=pathlib.Path(p);need(p.is_file() and not p.is_symlink(),'bad pinned file')
 with p.open('rb') as f:
  st=os.fstat(f.fileno());sig=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  for b in iter(lambda:f.read(8<<20),b''):h.update(b)
  need(sig(st)==sig(os.fstat(f.fileno()))==sig(p.stat()),'pinned file changed')
 return h.hexdigest()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def pin(p,rows=False):
 p=pathlib.Path(p);sz=p.stat().st_size
 if rows:need(sz>0 and sz%32==0,'bad BTD size')
 return dict(name=p.name,bytes=sz,sha256=sha(p),**({'rows':sz//32} if rows else {}))
def rng():
 q=np.random.get_state();return dict(torch=torch.get_rng_state(),cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],python=random.getstate(),numpy=(q[0],torch.tensor(q[1].astype(np.int64)),q[2],q[3],q[4]))
def restore_rng(q):
 torch.set_rng_state(q['torch'].cpu());need(len(q['cuda'])==(torch.cuda.device_count() if torch.cuda.is_available() else 0),'CUDA RNG topology')
 if q['cuda']:torch.cuda.set_rng_state_all([x.cpu() for x in q['cuda']])
 random.setstate(q['python']); n=q['numpy'];np.random.set_state((n[0],n[1].cpu().numpy().astype(np.uint32),n[2],n[3],n[4]))
def syncdir(p):
 fd=os.open(p,os.O_RDONLY);os.fsync(fd);os.close(fd)
def json_atomic(p,x):
 t=p.with_name(p.name+'.tmp');need(not t.exists(),'unreconciled pointer temp')
 with t.open('xb') as f:f.write(canonical(x));f.flush();os.fsync(f.fileno())
 os.replace(t,p);syncdir(p.parent)
class Checkpoints:
 def __init__(self,out,identity,expected_identity_sha,resume):
  self.out=pathlib.Path(out);self.out.mkdir(parents=True,exist_ok=True);self.identity=identity;self.id=digest(identity);need(self.id==expected_identity_sha,'identity approval mismatch')
  self.lock=(self.out/'run.lock').open('ab')
  try:
   fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   self.latest=self.out/'LATEST.json';old=list(self.out.glob('checkpoint-*.pt*'));need(not (self.out/'LATEST.json.tmp').exists(),'unreconciled latest temp');need(self.latest.exists()==resume,'explicit resume/new mode mismatch')
   if not resume:need(not old and not (self.out/'checkpoint.pt').exists(),'existing untrusted checkpoint or orphan')
   else:need(not (self.out/'checkpoint.pt').exists(),'untrusted legacy checkpoint')
   self.last=-1;self.pointer=None
  except BaseException:self.close();raise
 def close(self):
  if not self.lock.closed:
   fcntl.flock(self.lock,fcntl.LOCK_UN);self.lock.close()
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
 def _load_chain(self,dev):
  pointer=json.loads(self.latest.read_bytes());p=pointer;seen=set();latest_state=None;limit=self.identity['config']['steps']+1
  while p is not None:
   need(type(p) is dict and p['schema']==SCHEMA and p['run_identity_sha']==self.id,'pointer identity')
   step=p['step'];need(type(step) is int and 0<=step<limit,'checkpoint chain step');limit=step
   name=f"checkpoint-{step:09d}.pt";need(p['file']==name and name not in seen,'pointer filename/cycle');f=self.out/name;need(sha(f)==p['sha256'],'checkpoint SHA');seen.add(name)
   c=torch.load(f,map_location='cpu' if latest_state is not None else dev,weights_only=True);need(c['schema']==SCHEMA and c['run_identity_sha']==self.id and c['identity']==self.identity and type(c['step']) is int and c['step']==step,'checkpoint identity/step')
   if latest_state is None:latest_state=c
   p=c['previous']
  need(seen=={f.name for f in self.out.glob('checkpoint-*.pt*')},'unreconciled checkpoint orphan or missing generation')
  return pointer,latest_state
 def load(self,dev):
  self.pointer,c=self._load_chain(dev);self.last=c['step'];return c
 def save(self,c):
  step=c['step'];need(type(step) is int and self.last<step<=self.identity['config']['steps'],'nonmonotonic step');f=self.out/f'checkpoint-{step:09d}.pt';t=f.with_suffix('.pt.tmp');need(not f.exists() and not t.exists(),'checkpoint collision/unreconciled orphan');state=dict(c,schema=SCHEMA,run_identity_sha=self.id,identity=self.identity,previous=self.pointer)
  with t.open('xb') as q:torch.save(state,q);q.flush();os.fsync(q.fileno())
  os.link(t,f);t.unlink();syncdir(self.out);h=sha(f);p=dict(schema=SCHEMA,run_identity_sha=self.id,file=f.name,step=step,sha256=h);json_atomic(self.latest,p);self.last=step;self.pointer=p;return h
