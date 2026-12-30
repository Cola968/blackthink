import ast,copy,datetime as dt,fcntl,json,pathlib,runpy,tempfile,types
D=pathlib.Path(__file__).parent
for f in ('watchdog.py','verify_watchdog.py'):ast.parse((D/f).read_text())
w=runpy.run_path(str(D/'watchdog.py'));v=runpy.run_path(str(D/'verify_watchdog.py'))
def snap(x,**extra):return dict(cpu_ticks={'0':x,'1':x.copy()},disk_free=4000000000,mem_available=3000000000,runnable=2,visible_cpu_count=9,**extra)
a=snap([0]*8);b=snap([10,0,10,75,0,0,0,5]);r=w['rates'](a,b);assert not w['preflight'](r)
c=snap([5,0,5,85,0,0,0,5]);r=w['rates'](a,c);assert w['preflight'](r);v['compare'](r,v['ratios'](a,c))
x=snap([20,0,0,60,0,0,0,20]);z=w['rates'](a,x);streak={}
assert w['pressure'](x,z,streak,3250000000)is None and w['pressure'](x,z,streak,3250000000)is None and w['pressure'](x,z,streak,3250000000)=='STEAL_SUSTAINED'
x=snap([20,0,0,20,0,0,0,60]);assert w['pressure'](x,w['rates'](a,x),{},3250000000)=='EXTREME_STEAL'
x=dict(c,disk_free=3249999999);assert w['pressure'](x,r,{},3250000000)=='DISK_FLOOR'
x=dict(c,mem_available=2*1024**3-1);assert w['pressure'](x,r,{},3250000000)=='MEMORY_FLOOR'
x=dict(c,runnable=12);s={};assert w['pressure'](x,r,s,3250000000)is None and w['pressure'](x,r,s,3250000000)is None and w['pressure'](x,r,s,3250000000)=='RUNQUEUE_SUSTAINED'
try:w['rates'](c,a);raise AssertionError('counter rollback accepted')
except RuntimeError:pass
# stat with parenthesized process name and exact start ticks
text='42 (worker name (x)) S 10 42 42 '+' '.join(['0']*15)+' 12345 0 0'
q=w['parse_stat'](text);assert q['pid']==42 and q['ppid']==10 and q['pgid']==42 and q['sid']==42 and q['start']==12345,q
def p(pid,ppid,pg,sid,start):return dict(pid=pid,ppid=ppid,pgid=pg,sid=sid,start=start,state='S')
anchor=(10,100);known=set();groups=set()
table={10:p(10,1,10,10,100),20:p(20,10,20,20,200),21:p(21,20,20,20,201),99:p(99,1,99,99,900)}
own=w['descendants'](table,anchor,known,groups);assert {x['pid']for x in own}=={10,20,21}and groups=={(10,100),(20,200)}
# Authenticated orphan remains in known worker group; unrelated reused pid/new session is not adopted.
table={21:p(21,1,20,20,201),22:p(22,1,20,20,202),20:p(20,1,20,20,999),99:p(99,1,99,99,900)}
# A reused group leader PID cannot coexist with an old live group of same numeric ID on Linux;
# model it separately rather than assume impossible state.
orphans={k:v for k,v in table.items()if k!=20};own=w['descendants'](orphans,anchor,known,groups);assert {x['pid']for x in own}=={21,22}
reused={20:p(20,1,20,20,999),23:p(23,20,20,20,998)};assert w['descendants'](reused,anchor,known,groups)==[]
try:w['boundaries'](types.SimpleNamespace(),w['STOP']-dt.timedelta(seconds=1));raise AssertionError('early boundary accepted')
except RuntimeError as err:assert str(err)=='not actual 15:00Z boundary'
# Temporary synthetic file lock only, never touch production night-controller.lock.
with tempfile.TemporaryDirectory()as d:
 d=pathlib.Path(d);p=d/'lock';p.touch()
 with p.open('rb')as a,p.open('rb')as b:
  fcntl.flock(a,fcntl.LOCK_EX|fcntl.LOCK_NB)
  try:fcntl.flock(b,fcntl.LOCK_EX|fcntl.LOCK_NB);raise AssertionError('busy lock accepted')
  except BlockingIOError:pass
 l=d/'lease.json';wall=w['STOP']+dt.timedelta(seconds=60)
 data=dict(schema='SEE_TIMED_ROOT_LEASE_V1',lease_id='SYNTHETIC-NOT-AUTHORIZATION',cpus=[0,1,2,3],monitor_cpu=4,no_other_jobs_verified=True,training_locked=True,qa_sha='synthetic',gate_sha=w['GATE'],manifest_sha=w['MF'],source_key_sha=w['SOURCE_KEYS'],source_gid_sha=w['SOURCE_GIDS'],issued_utc=wall.isoformat(),expires_utc=(wall+dt.timedelta(seconds=100)).isoformat());l.write_text(json.dumps(data))
 ar=types.SimpleNamespace(lease=l,lease_sha=w['sha'](l),lease_id=data['lease_id'],cpus=tuple(data['cpus']),monitor_cpu=4,qa_sha='synthetic',lease_seconds=90)
 assert w['lease'](ar,wall)==data
 data['training_locked']=False;l.write_text(json.dumps(data));ar.lease_sha=w['sha'](l)
 try:w['lease'](ar,wall);raise AssertionError('training unlocked lease accepted')
 except RuntimeError as err:assert 'attestations'in str(err)
print('synthetic metadata PASS: no engine, no production lock, no actual CPU idle/pressure sampling')

