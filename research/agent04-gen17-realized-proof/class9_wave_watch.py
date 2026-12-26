"""Bounded direct process wave, inherited root watchdog group, no detached children."""
import ctypes,datetime as dt,hashlib,importlib.util,os,pathlib,selectors,signal,subprocess,time
P=pathlib.Path
HELPER='d038e3951f13333b5f3bc7db099bd133b1c073c862fb3b7b2601cb654767fcfd'
def helper():
 p=P(__file__).resolve().parents[1]/'agent05-quarantine-outer-inventory/zip_root_sequence_controller.py'
 if hashlib.sha256(p.read_bytes()).hexdigest()!=HELPER:raise ValueError('exact E117 subreaper guard pin')
 sp=importlib.util.spec_from_file_location('e117_guard',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
h=helper();need=h.need;utc=h.utc;LOG_CAP=8192
def init_watch():
 h.subreaper();signal.signal(signal.SIGTERM,h.stop_handler);signal.signal(signal.SIGINT,h.stop_handler)
def reap(procs):
 for p in procs:p.poll()
 direct={p.pid for p in procs}
 for pid,r in h.descendants().items():
  if pid not in direct and r[1]==os.getpid()and r[0]in ('Z','X'):
   try:os.waitpid(pid,os.WNOHANG)
   except ChildProcessError:pass
def cleanup(procs):
 for sig,sec in ((signal.SIGTERM,.4),(signal.SIGKILL,2)):
  end=time.monotonic()+sec
  while time.monotonic()<end:
   reap(procs);rows=h.descendants()
   if not rows:return
   for pid,r in rows.items():h.signal_identity(pid,r[3],sig)
   time.sleep(.025)
 reap(procs);need(not h.descendants(),'all wave descendants must terminate and reap')
def run_wave(tasks,absolute_mono,guard,pythonpath=None):
 """tasks list (argv, expiry UTC, log_path, exit_path); no archive logic."""
 need(1<=len(tasks)<=4 and h.STOP_SIGNAL is None,'fresh bounded wave')
 if h.descendants():cleanup([]);raise ValueError('unexpected preexisting descendant')
 env=dict(h.CLEAN_ENV)
 if pythonpath is not None:
  q=P(pythonpath);need(q.is_absolute()and q.resolve()==q and q.is_dir(),'exact explicit child import path');env['PYTHONPATH']=str(q)
 h.subreaper();start=utc();t0=time.monotonic();procs=[];data=[];sel=selectors.DefaultSelector();reason=None
 deadline=min([absolute_mono]+[t0+(t[1]-start).total_seconds()for t in tasks])
 need(deadline>t0,'wave deadline')
 try:
  for argv,expiry,log,ex in tasks:
   guard();need(h.STOP_SIGNAL is None and not log.exists()and not ex.exists(),'fresh child witness + no signal')
   p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=False,env=env)
   procs.append(p);data.append(bytearray());os.set_blocking(p.stdout.fileno(),False);sel.register(p.stdout,selectors.EVENT_READ,len(procs)-1)
  direct={p.pid for p in procs}
  while True:
   if h.STOP_SIGNAL is not None:reason='external stop signal';break
   if time.monotonic()>=deadline or any(utc()>=t[1]for t in tasks):reason='absolute deadline';break
   guard();rows=h.descendants()
   if any(pid not in direct for pid in rows):reason='unexpected subprocess descendant';break
   if any(r[2]!=os.getpgrp()for r in rows.values()):reason='child escaped outer process group';break
   if any(p.poll() not in (None,0)for p in procs):reason='nonzero actual child exit';break
   for key,_ in sel.select(timeout=min(.1,max(0,deadline-time.monotonic()))):
    j=key.data
    try:b=os.read(key.fd,4096)
    except BlockingIOError:continue
    if not b:sel.unregister(key.fileobj)
    else:
     room=LOG_CAP-len(data[j]);data[j].extend(b[:max(0,room)])
     if len(b)>room:reason='stdout/stderr cap';break
   if reason:break
   if all(p.poll()is not None for p in procs)and not sel.get_map():break
  if reason:cleanup(procs)
  for p in procs:p.wait(timeout=2)
  reap(procs)
  if h.descendants():reason=reason or 'descendant after exit';cleanup(procs)
  if any(p.returncode!=0 for p in procs):reason=reason or 'nonzero actual child exit'
  if h.STOP_SIGNAL is not None:reason=reason or 'external stop signal'
  if time.monotonic()>=deadline:reason=reason or 'terminal deadline exhausted'
  guard()
 except BaseException as e:
  reason=reason or ('wave exception: '+type(e).__name__);cleanup(procs)
 finally:
  sel.close()
  for p in procs:p.stdout.close()
  if h.descendants()or any(p.poll()is None for p in procs):cleanup(procs)
 need(not h.descendants(),'wave terminal no descendant')
 results=[]
 for p,t,buf in zip(procs,tasks,data):
  rc=p.wait(timeout=2);log_sha=h.write_new(t[2],bytes(buf));exit_sha=h.write_new(t[3],(str(rc)+'\n').encode())
  results.append(dict(actual_pid=p.pid,actual_process_group=os.getpgrp(),actual_exit=rc,no_active_process_group=True,zombie_members=[],started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-t0,log_sha256=log_sha,exit_sha256=exit_sha,terminal_block_reason=reason))
 need(len(results)==len(tasks),'partial wave spawn; no next')
 return results
