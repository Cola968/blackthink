"""Inactive external checkpoint guard. Original trainer never edited; no launch on import."""
import hashlib,json,os,pathlib,subprocess,fcntl,shutil,time,signal
SCHEMA='BLACKTHINK-XL-EXTERNAL-SEGMENT-v1'
def need(ok,msg):
 if not ok: raise RuntimeError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(p):
 h=hashlib.sha256();p=pathlib.Path(p);need(p.is_file() and not p.is_symlink(),'bad file')
 with p.open('rb') as f:
  sig=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_ctime_ns,s.st_mtime_ns)
  s=sig(os.fstat(f.fileno()))
  for b in iter(lambda:f.read(8<<20),b''):h.update(b)
  need(s==sig(os.fstat(f.fileno()))==sig(p.stat()),'file changed')
 return h.hexdigest()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def syncdir(p):
 fd=os.open(p,os.O_RDONLY);os.fsync(fd);os.close(fd)
def atomic_json(p,x):
 t=p.with_name(p.name+'.tmp');need(not t.exists(),'unreconciled tmp')
 with t.open('xb') as f:f.write(canonical(x));f.flush();os.fsync(f.fileno())
 os.replace(t,p);syncdir(p.parent)
def copy_new(src,dst,h):
 need(sha(src)==h and not dst.exists(),'copy pin/collision');t=dst.with_suffix(dst.suffix+'.tmp');need(not t.exists(),'orphan tmp')
 with src.open('rb') as f,t.open('xb') as g:shutil.copyfileobj(f,g,8<<20);g.flush();os.fsync(g.fileno())
 need(sha(t)==h,'copy mismatch');os.link(t,dst);t.unlink();syncdir(dst.parent)
def actual_checkpoint(p):
 import torch,math
 c=torch.load(p,map_location='cpu',weights_only=True);need(set(c)=={'model','opt','ema','step','used'},'unexpected state format');need(type(c['step']) is int and c['step']>0 and math.isfinite(c['used']) and c['used']>=0,'step/time')
 need(c['model'].keys()==c['ema'].keys() and len(c['model'])>0,'EMA mismatch');need(all(torch.is_tensor(v) and v.shape==c['ema'][k].shape and torch.isfinite(v).all().item() and torch.isfinite(c['ema'][k]).all().item() for k,v in c['model'].items()),'bad tensor');need('state' in c['opt'] and 'param_groups' in c['opt'],'optimizer missing');return c['step']
class SegmentGuard:
 def __init__(self,out,identity,expected_sha,resume,validator=actual_checkpoint):
  self.out=pathlib.Path(out);self.out.mkdir(parents=True,exist_ok=True);self.identity=identity;self.id=digest(identity);self.validator=validator;need(self.id==expected_sha,'identity approval mismatch');self.steps=identity['config']['steps'];need(self.steps in (200,12000),'probe/full steps');self.lock=(self.out/'run.lock').open('ab');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  try:
   self.g=self.out/'generations';self.g.mkdir(exist_ok=True);self.child=self.out/'child';self.child.mkdir(exist_ok=True);self.latest=self.out/'LATEST.json';need(self.latest.exists()==resume and not (self.out/'LATEST.json.tmp').exists(),'explicit resume mismatch');need(not (self.child/'checkpoint.pt.tmp').exists(),'child temp orphan');self.history=[]
   if resume:
    q=json.loads(self.latest.read_bytes());need(q['schema']==SCHEMA and q['identity_sha']==self.id,'pointer identity');self.history=q['history'];need(self.history,'empty history');last=0
    for h in self.history:
     need(h['step']==min(last+1000,self.steps) and h['name']==f"checkpoint-{h['step']:09d}.pt",'history sequence');p=self.g/h['name'];need(sha(p)==h['sha256'] and self.validator(p)==h['step'],'history mismatch');self.receipt(h['remote_receipt'],h['step'],h['sha256']);last=h['step']
   need(sorted(x.name for x in self.g.iterdir())==sorted(h['name'] for h in self.history),'uncommitted/orphan generations');p=self.child/'checkpoint.pt'
   if self.history:
    h=self.history[-1]
    if p.exists():need(sha(p)==h['sha256'],'uncommitted child checkpoint')
    else:copy_new(self.g/h['name'],p,h['sha256'])
   else:need(not p.exists() and not any(self.child.iterdir()),'untrusted child output')
  except BaseException:self.close();raise
 def receipt(self,r,step,h):
  need(r['sha256']==h and r['step']==step and r['identity_sha']==self.id and r['verified_private_readback'] is True,'durable receipt mismatch')
  if self.identity.get('fake'):need(r.get('synthetic_only') is True,'fake test must be marked')
  else:need(r.get('synthetic_only') is not True and all(isinstance(r.get(k),str) and r[k] for k in ('private_version_id','remote_checkpoint_path','remote_history_sha256','remote_readback_sha256')) and r['remote_readback_sha256']==h,'missing actual private version readback')
 def close(self):
  if not self.lock.closed:fcntl.flock(self.lock,fcntl.LOCK_UN);self.lock.close()
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
 def run_segment(self,cmd,persist,env=None,timeout=9*3600):
  prev=self.history[-1]['step'] if self.history else 0;need(prev<self.steps,'already completed');expected=min(prev+1000,self.steps);log=self.out/f'child-{expected:09d}.log';need(not log.exists(),'prior incomplete/ambiguous segment');need(not (self.child/'teacher.pt').exists() and not (self.child/'result.json').exists(),'unexpected completed artifact');need(0<timeout<=9*3600,'bounded segment')
  start=time.monotonic()
  with log.open('xb') as f:
   p=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,start_new_session=True)
   try:rc=p.wait(timeout=timeout)
   except subprocess.TimeoutExpired:
    # Only the just-created, separately owned process group; never touch a prior/unknown worker.
    if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
    try:p.wait(timeout=10)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    raise RuntimeError('own bounded segment timed out; hold child and inspect output')
   finally:f.flush();os.fsync(f.fileno())
  elapsed=time.monotonic()-start
  need(rc==(75 if expected<self.steps else 0),'child exit not expected; hold');need(not (self.child/'checkpoint.pt.tmp').exists(),'child temp orphan');q=self.child/'checkpoint.pt';need(self.validator(q)==expected,'wrong checkpoint step');h=sha(q);name=f'checkpoint-{expected:09d}.pt';f=self.g/name;copy_new(q,f,h)
  receipt=persist(f,expected,h,self.id);self.receipt(receipt,expected,h);need(sha(f)==h and sha(q)==h,'checkpoint mutated during persist')
  self.history.append(dict(step=expected,name=name,sha256=h,remote_receipt=receipt));atomic_json(self.latest,dict(schema=SCHEMA,identity_sha=self.id,history=self.history));return dict(step=expected,rc=rc,log_sha=sha(log),checkpoint_sha=h,segment_wall_seconds=elapsed,positions_per_second=(expected-prev)*self.identity['config'].get('batch',16384)/elapsed)
