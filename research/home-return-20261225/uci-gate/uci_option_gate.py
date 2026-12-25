"""Fail closed before creating any match workers. Exact binary/net SHA, UCI options and ranges, kill/reap on timeout."""
from pathlib import Path
import argparse,hashlib,json,re,subprocess,sys
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def command(exe,commands):
 p=subprocess.Popen([str(exe.resolve())],cwd=exe.resolve().parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 try:
  try:out,_=p.communicate(commands+'\nquit\n',timeout=10)
  except subprocess.TimeoutExpired:p.kill();out,_=p.communicate();raise RuntimeError('UCI process timed out and was killed/reaped')
  if p.returncode!=0:raise RuntimeError('UCI process returned '+str(p.returncode))
  return out,p.returncode
 finally:
  if p.poll()is None:p.kill();p.wait()
def parse(out):
 assert 'uciok'in out.splitlines()
 result={}
 for line in out.splitlines():
  m=re.fullmatch(r'option name (.*?) type (spin|check|combo|string|button)(?: (.*))?',line)
  if not m:continue
  name,kind,tail=m.groups();tail=tail or '';assert name not in result
  v={'type':kind,'raw':line}
  if kind=='spin':
   for k in ('min','max','default'):
    a=re.search(r'(?:^| )'+k+r' (-?\d+)(?: |$)',tail);assert a;v[k]=int(a.group(1))
  elif kind=='check':v['default']=re.search(r'default (true|false)',tail).group(1)
  elif kind=='combo':v['values']=re.findall(r' var (.*?)(?= var |$)',' '+tail)
  result[name]=v
 return result
def validate(opts,requests):
 errors=[]
 for name,val in requests.items():
  if name not in opts:errors.append(f'{name}: absent');continue
  v=opts[name];kind=v['type']
  if kind=='spin':
   try:n=int(val)
   except ValueError:errors.append(f'{name}: not integer');continue
   if not v['min']<=n<=v['max']:errors.append(f'{name}: outside {v["min"]}..{v["max"]}')
  elif kind=='check' and val not in ('true','false'):errors.append(f'{name}: expected true/false')
  elif kind=='combo' and val not in v['values']:errors.append(f'{name}: invalid combo')
  elif kind=='button':errors.append(f'{name}: button not supported for match parameters')
 return errors
def main():
 a=argparse.ArgumentParser();a.add_argument('--engine',type=Path,required=True);a.add_argument('--engine-sha',required=True);a.add_argument('--net',type=Path,required=True);a.add_argument('--net-sha',required=True);a.add_argument('--opt',action='append',default=[]);a.add_argument('--report',type=Path,required=True);z=a.parse_args()
 assert sha(z.engine)==z.engine_sha and sha(z.net)==z.net_sha
 out,rc=command(z.engine,'uci');opts=parse(out);requests={}
 for x in z.opt:
  k,v=x.split('=',1);assert k not in requests;requests[k]=v
 errs=validate(opts,requests)
 r=dict(scope='Preflight only, no match workers, no training or production claims',engine_sha256=z.engine_sha,net_sha256=z.net_sha,requested=requests,available_option_count=len(opts),requested_option_info={k:opts[k]for k in requests if k in opts},errors=errs,uci_exit=rc,match_worker_started=False,process_reaped=True)
 if not errs:
  configured={'EvalFile':str(z.net.resolve()),'Threads':'1','Hash':'64',**requests};errs+=validate(opts,configured)
  if not errs:
   commands='uci\n'+'\n'.join('setoption name '+name+' value '+v for name,v in configured.items())+'\nisready'
   out,rc=command(z.engine,commands);assert 'readyok'in out.splitlines();r['config_exit']=rc;r['readyok']=True;r['config_output_tail']=out.splitlines()[-8:]
 r['status']='PASS'if not errs else 'BLOCK';z.report.write_text(json.dumps(r,indent=2)+'\n');print(r['status'],errs);sys.exit(0 if not errs else 3)
if __name__=='__main__':main()
