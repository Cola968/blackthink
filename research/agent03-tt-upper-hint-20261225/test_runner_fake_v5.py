#!/usr/bin/env python3
"""Software-only fake executable checks. No import main call or engine/build/test invocation."""
import copy,datetime,os,pathlib,subprocess,sys,time,types
from unittest.mock import patch
import runner as r
v=r.v;n=0
def check(ok):
    global n
    assert ok;n+=1
def reject(f):
    global n
    try:f()
    except (RuntimeError,InterruptedError):n+=1
    else:raise AssertionError('unsafe acceptance '+str(n))
r.prepare_subreaper()
root=os.getpid();group=os.getpgrp()
def no_children():
    r.reap_adopted();return not r.descendants(r.proc_snapshot(),root)
def fake_deadline(seconds=10):
    t=r.now();return r.Deadline(t+datetime.timedelta(seconds=seconds+2),t,seconds)
def launch(argv,cap=2,deadline=None,guard=lambda:None):
    return r.run_child(argv,pathlib.Path(argv[0]).resolve(),'/tmp',{'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1'},None,subprocess.DEVNULL,cap,deadline or fake_deadline(),guard,group)
check(launch(['/usr/bin/true'])[0]==0);check(no_children())
check(launch(['/usr/bin/false'])[0]==1);check(no_children())
py=sys.executable
sleep=[py,'-B','-c','import time;time.sleep(10)']
t=time.monotonic();reject(lambda:launch(sleep,0.12));check(time.monotonic()-t<2.0 and no_children())
t=time.monotonic();reject(lambda:launch(sleep,2,fake_deadline(0.13)));check(time.monotonic()-t<2.0 and no_children())
nested=[py,'-B','-c','import subprocess,sys,time;subprocess.Popen([sys.executable,"-B","-c","import time;time.sleep(10)"]);time.sleep(10)']
reject(lambda:launch(nested,.2));check(no_children())
orphan=[py,'-B','-c','import subprocess,sys;subprocess.Popen([sys.executable,"-B","-c","import time;time.sleep(10)"])']
reject(lambda:launch(orphan));check(no_children())
escaped=[py,'-B','-c','import subprocess,sys,time;subprocess.Popen([sys.executable,"-B","-c","import time;time.sleep(10)"],start_new_session=True);time.sleep(10)']
reject(lambda:launch(escaped));check(no_children())
calls=0
def failing_guard():
    global calls
    calls+=1
    if calls>=2:raise RuntimeError('synthetic low memory')
reject(lambda:launch(sleep,2,guard=failing_guard));check(calls==2 and no_children())
# Real read-only mount/space preflight and synthetic threshold failures only.
check(r.fs_guard(v.BASE_DIR)['scratch_bytes']<v.WATCHDOG['scratch_cap_bytes'])
with patch.object(r,'free_bytes',lambda p:0):reject(lambda:r.fs_guard(v.BASE_DIR))
with patch.object(r,'mem_available',lambda:0):reject(lambda:r.fs_guard(v.BASE_DIR))
with patch.object(r,'scratch_size',lambda p:v.WATCHDOG['scratch_cap_bytes']+1):reject(lambda:r.fs_guard(v.BASE_DIR))
# Parent process tree fixture, no process launches.
snap={1:(0,1,1,1,'S'),2:(1,1,1,2,'S'),3:(2,1,1,3,'S'),4:(1,4,4,4,'S'),5:(99,5,5,5,'S')}
check(r.descendants(snap,1)=={2,3,4});check(r.descendants(snap,2)=={3})
# Exact pure launcher vector, no launcher invocation and no real grant.
c=pathlib.Path('/tmp/AG03-FAKE')
g={'issued_utc':'2026-12-26T01:00:00Z','deadline_utc':'2026-12-26T01:12:00Z','cpu':4,'env':v.clean_env(c)}
cap,outer,argv=r.launch_vector(c,g,'a'*64,'2026-12-26T01:00:10.500000Z')
check(cap==707 and outer==v.outer_command(c,'a'*64,'2026-12-26T01:00:10.500000Z',707))
check(argv[:2]==['/usr/bin/env','-i'] and argv[-len(outer)-3:-len(outer)]==['/usr/bin/taskset','-c','4'] and argv[-len(outer):]==outer)
reject(lambda:r.launch_vector(c,g,'a'*64,'2026-12-26T01:12:00Z'))
print(n,'fake executable / resource / process cleanup checks PASS')
