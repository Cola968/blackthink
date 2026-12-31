"""External GPU monitor/metric parser; no runtime starts on import. Validation stays with Opus."""
import csv, io, json, math, re, subprocess, time
FIELDS=('index','name','memory.used','memory.total','utilization.gpu','power.draw')
def parse_nvsmi(text):
 out=[]
 for row in csv.reader(io.StringIO(text)):
  if len(row)!=len(FIELDS):raise ValueError('incomplete nvidia-smi row')
  gpu,name,used,total,util,power=(x.strip() for x in row)
  def numeric(x):
   if x in ('[N/A]','N/A','[Not Supported]'):return None
   y=float(x);assert math.isfinite(y) and y>=0;return y
  q=dict(index=int(gpu),name=name,used_MiB=numeric(used),total_MiB=numeric(total),util_pct=numeric(util),watts=numeric(power))
  if q['used_MiB'] is None or q['total_MiB'] is None or q['used_MiB']>q['total_MiB']:raise ValueError('bad VRAM sample')
  out.append(q)
 if len({x['index'] for x in out})!=len(out):raise ValueError('duplicate GPU sample')
 return out
def sample():
 p=subprocess.run(['nvidia-smi','--query-gpu='+','.join(FIELDS),'--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
 return dict(monotonic_s=time.monotonic(),gpus=parse_nvsmi(p.stdout))
def sample_summary(records,index):
 rows=[g for q in records for g in q['gpus'] if g['index']==index]
 if not rows:return {'samples':0,'peak_nvsmi_MiB':None}
 return {'samples':len(rows),'peak_nvsmi_MiB':max(g['used_MiB'] for g in rows),'total_MiB':rows[0]['total_MiB'],'gpu':rows[0]['name']}
def train_log(text):
 out=[]
 for line in text.splitlines():
  m=re.fullmatch(r'step (\d+) loss ([0-9.eE+\-]+) ([0-9.eE+\-]+) kpos/s',line.strip())
  if m:
   s,l,k=int(m[1]),float(m[2]),float(m[3]);assert s>0 and math.isfinite(l) and l>=0 and math.isfinite(k) and k>=0
   out.append(dict(step=s,training_mse=l,logged_kpos_s=k))
 return out
def local_exam_guard(result,kind,steps):
 assert result['kind']==kind and result['args']['steps']==steps and result['args']['lam']==0 and result['exam']=={}
 for k in ('train_seconds','vram_mb','label_kpos_s'):
  v=result[k];assert isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>=0
 return {'trainer_train_seconds':result['train_seconds'],'peak_allocated_MiB':result['vram_mb'],'label_kpos_s':result['label_kpos_s'],'validation_status':'OPUS_LOCAL_ONLY_PENDING','validation_error':None}
