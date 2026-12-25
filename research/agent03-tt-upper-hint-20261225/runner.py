#!/usr/bin/env python3
"""DRAFT ONLY. Future source-specific candidate run; root owner authority is external.
No entry point is called by import or by offline tests.
"""
import argparse,ctypes,datetime,hashlib,json,math,os,pathlib,re,resource,shutil,signal,stat,subprocess,sys,time
import strict_e106_verifier_v5 as v
P=pathlib.Path
WORK=P('/workspace/scratch/972cfbcc380e')
POLL=v.WATCHDOG['poll_ms']/1000
def now():
    return datetime.datetime.now(datetime.timezone.utc)
def stamp(t=None):
    return (t or now()).isoformat(timespec='microseconds').replace('+00:00','Z')
def write_json(path,value):
    with path.open('x') as f:
        f.write(v.canon(value)+'\n');f.flush();os.fsync(f.fileno())
def append_json(path,value):
    with path.open('a') as f:
        f.write(v.canon(value)+'\n');f.flush();os.fsync(f.fileno())
def read_cmdline(pid):
    return [x.decode() for x in (P('/proc')/str(pid)/'cmdline').read_bytes().split(b'\0') if x]
def free_bytes(path):
    x=os.statvfs(path);return x.f_bavail*x.f_frsize
def mem_available():
    m=re.findall(r'^MemAvailable:\s+(\d+) kB$',P('/proc/meminfo').read_text(),re.M)
    v.need(len(m)==1,'MemAvailable unavailable');return int(m[0])*1024
def scratch_size(c):
    total=0
    for root,dirs,files in os.walk(c,followlinks=False):
        for n in dirs+files:
            x=P(root)/n;st=x.lstat()
            v.need(stat.S_ISDIR(st.st_mode)or stat.S_ISREG(st.st_mode),'scratch symlink/special file '+str(x))
            # Both logical and allocated space are bounded; count hard links conservatively.
            total+=max(st.st_blocks*512,st.st_size)
    return total
def fs_guard(c):
    fs=[]
    for line in P('/proc/self/mountinfo').read_text().splitlines():
        left,sep,right=line.partition(' - ')
        if sep and left.split()[4]=='/tmp':fs.append(right.split()[0])
    v.need(fs and all(x=='tmpfs' for x in fs) and os.stat(c).st_dev==os.stat('/tmp').st_dev!=os.stat(WORK).st_dev,'distinct tmpfs mount required')
    d={'workspace_free':free_bytes(WORK),'tmp_free':free_bytes(c),'mem_available':mem_available(),'scratch_bytes':scratch_size(c)}
    w=v.WATCHDOG
    v.need(d['workspace_free']>=w['workspace_min_bytes'] and d['tmp_free']>=w['tmp_min_bytes'] and d['mem_available']>=w['memory_min_bytes'] and d['scratch_bytes']<=w['scratch_cap_bytes'],'live disk/memory/scratch guard')
    return d
class Deadline:
    def __init__(self,deadline,launch,cap):
        # The global deadline is absolute UTC, not a fresh 720s lease from runner startup.
        self.wall=min(deadline-datetime.timedelta(seconds=v.WATCHDOG['kill_after_seconds']),launch+datetime.timedelta(seconds=cap))
        self.mono=time.monotonic()+max(0,(self.wall-now()).total_seconds())
    def left(self):
        return min((self.wall-now()).total_seconds(),self.mono-time.monotonic())
    def check(self):
        v.need(self.left()>0,'absolute global deadline reached')
def proc_snapshot():
    out={}
    for p in P('/proc').iterdir():
        if not p.name.isdecimal():continue
        try:
            a=(p/'stat').read_text().rsplit(')',1)[1].split()
            out[int(p.name)]=(int(a[1]),int(a[2]),int(a[3]),int(a[19]),a[0])
        except (FileNotFoundError,ProcessLookupError):continue
    return out
def descendants(s,root):
    seen={root}
    while True:
        new={pid for pid,x in s.items() if x[0] in seen}
        if new<=seen:return seen-{root}
        seen|=new
def prepare_subreaper():
    libc=ctypes.CDLL(None,use_errno=True)
    v.need(libc.prctl(36,1,0,0,0)==0,'cannot set child subreaper')
    flag=ctypes.c_int()
    v.need(libc.prctl(37,ctypes.byref(flag),0,0,0)==0 and flag.value==1,'child subreaper not enabled')
def reap_adopted():
    while True:
        try:
            child,_=os.waitpid(-1,os.WNOHANG)
            if child==0:return
        except ChildProcessError:return
def signal_identity(pid,record,sig):
    # PID identity is starttime; pidfd closes the check/signal PID-reuse gap.
    try:
        fd=os.pidfd_open(pid)
    except ProcessLookupError:return
    try:
        cur=proc_snapshot().get(pid)
        if cur is not None and cur[3]==record[3]:
            try:signal.pidfd_send_signal(fd,sig)
            except ProcessLookupError:pass
    finally:os.close(fd)
def assert_group(root,group):
    s=proc_snapshot()
    for pid in descendants(s,root):
        v.need(s[pid][1]==group,'nested child escaped isolated watchdog process group')
def cleanup(root,proc=None):
    """Terminate then kill all descendants, including any escaped child reparented to subreaper."""
    stop=time.monotonic()+0.6
    while True:
        if proc is not None:proc.poll()
        if proc is None or proc.returncode is not None:reap_adopted()
        s=proc_snapshot();ids=descendants(s,root)
        if not ids:return True
        if time.monotonic()>=stop:break
        for pid in ids:signal_identity(pid,s[pid],signal.SIGTERM)
        time.sleep(0.03)
    stop=time.monotonic()+0.65
    while True:
        if proc is not None:proc.poll()
        if proc is None or proc.returncode is not None:reap_adopted()
        s=proc_snapshot();ids=descendants(s,root)
        if not ids:return True
        if time.monotonic()>=stop:return False
        for pid in ids:signal_identity(pid,s[pid],signal.SIGKILL)
        time.sleep(0.03)
def run_child(argv,exe,cwd,env,stdin,out,cap,deadline,guard,group):
    """Direct actual executable PID; same group as external GNU timeout; no detached inner timeout."""
    root=os.getpid();proc=None
    t=time.monotonic();start=stamp()
    try:
        deadline.check();guard()
        proc=subprocess.Popen(argv,executable=str(exe),cwd=cwd,env=env,stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=False,close_fds=True)
        if stdin is not None:
            proc.stdin.write(stdin);proc.stdin.close()
        while True:
            deadline.check()
            v.need(time.monotonic()-t<=cap,'per-command monotonic timeout')
            guard();assert_group(root,group)
            rc=proc.poll()
            if rc is not None:break
            time.sleep(min(POLL, max(0.001,cap-(time.monotonic()-t)),max(0.001,deadline.left())))
        reap_adopted()
        v.need(not descendants(proc_snapshot(),root),'command returned with unreaped descendants')
        return rc,proc.pid,start,stamp()
    except BaseException:
        v.need(cleanup(root,proc),'descendant cleanup failed; outer group watchdog required')
        raise
def stage_preflight(c,grant,grant_sha):
    v.validate_grant(c,grant,grant_sha)
    v.need(c.parent==P('/tmp') and c.resolve()==c and c.is_dir() and not(c.stat().st_mode&0o077),'dedicated private scratch root')
    expected_top={'candidate','candidate-build','home','tmp','runner.py','strict_e106_verifier_v5.py','grant.json','base-diag.cpp','candidate-diag.cpp','base-driver.cpp','candidate-driver.cpp'}
    v.need({x.name for x in c.iterdir()}==expected_top,'stage extras or missing')
    for n in ('candidate','candidate-build','home','tmp'):
        p=c/n;v.need(p.is_dir()and p.resolve()==p and not p.is_symlink(),'stage directory')
        if n!='candidate':v.need(not list(p.iterdir()),'scratch directory not empty: '+n)
    expected=dict(v.PIN['input_sha']);expected.update(v.CHANGED)
    v.validate_tree_manifest(v.tree_manifest(c/'candidate'),expected)
    v.validate_tree_manifest(v.tree_manifest(v.BASE_DIR/'base'),v.PIN['input_sha'])
    v.need(v.sha(v.BASE_DIR/'START.json')==v.START_SHA and v.sha(v.E106_DIR/'TERMINAL.json')==v.E106_SHA,'old receipt pins')
    v.need(v.sha(v.NET_PATH)==v.NET,'exact Gen13 net')
    dep=json.loads((v.BASE_DIR/'dependency.json').read_text());v.need(v.exact(dep,v.PIN['dep'])and v.sha(P(dep['python']).resolve())==dep['python_binary_sha256'],'dependency pins')
    v.pinned_chess()
    for f,h in v.PIN['base_build_sha'].items():v.need(v.sha(v.BASE_DIR/'base-build'/f)==h,'E103 base build pin')
    for f,h in v.PIN['original_logs'].items():v.need(v.sha(v.BASE_DIR/f)==h,'original raw test log pin')
    v.need(v.sha(v.E106_DIR/'n5-classical-local')==v.OLD_BIN,'old local binary pin')
    for f,h in v.OLD_BLOBS.items():
        p=v.E106_DIR/'old'/f;data=p.read_bytes();v.need(p.is_file()and not p.is_symlink()and hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==h,'old N5 source mismatch')
    for f,h,vec,n in [('N5-local-bench5.log','ac532723b7037992aa3a04c86a93c547eff0c002b3577ff9ce1b24b8e6475abc',v.N5_SIG,34018),('MAX-exact-E103-bench5.log','7ee9f6a2d0cb9458b1c9d002034d5d117a47740fd9e580086ae84abaae40badf',v.MAX_SIG,34256)]:
        p=v.E106_DIR/f;v.need(v.sha(p)==h,'E106 raw vector pin');v.bench(p.read_bytes(),vec,n)
    for arm in ('base','candidate'):
        v.need(v.sha(c/(arm+'-diag.cpp'))==v.DIAG_SHA[arm] and v.sha(c/(arm+'-driver.cpp'))==v.DRIVER_SHA,'exact diagnostic source pins')
    for tool,(path,h)in v.TOOL_PINS.items():v.need(str(P(shutil.which(tool)).resolve())==path and v.sha(path)==h,'compiler/archive pin')
    fs_guard(c)
    return expected
def gate_after(name,raw,c,rc,rows,offlogs,chess):
    if name=='candidate-futility-build':
        x=raw.decode();v.need('/c++/14/sstream:' in x and '__xfer_bufptrs' in x and 'redeclared with different access' in x,'different futility compile issue')
    if name.startswith('candidate-test-'):
        t=name.removeprefix('candidate-test-');v.compare_suite(t,(v.BASE_DIR/('base-test-'+t+'.log')).read_bytes(),raw,c/'candidate-build',rc)
    if name=='candidate-real-uci':
        x=raw.decode().splitlines();v.need('option name TTUpperHint type spin default 0 min 0 max 1' in x and 'info string EvalFile loaded: hidden 512' in x and 'readyok' in x,'actual Gen13 UCI readiness')
    if name=='candidate-classical-bench5':v.bench(raw,v.MAX_SIG,34256)
    if name.startswith('search-'):
        m=re.fullmatch(r'search-50000-(\d\d)-(base|candidate)-0',name);v.need(m is not None,'search plan malformed')
        i=int(m[1]);arm=m[2];result=v.parse_result(raw,v.PIN['fens'][i],chess)
        offlogs[i,arm]=raw
        rows.append({'fen_id':i,'arm':arm,'mode':0,'nodes_limit':50000,'result':result,'counts':[0]*5})
        if arm=='candidate':v.need(v.exact(v.parse_result(offlogs[i,'base'],v.PIN['fens'][i],chess),result),'OFF pair mismatch')
def handle_stop(sig,frame):
    raise InterruptedError('outer watchdog signal '+str(sig))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--grant-sha',required=True);parser.add_argument('--launch-utc',required=True);parser.add_argument('--outer-cap',required=True,type=int)
    args=parser.parse_args();c=P(__file__).absolute().parent
    os.umask(0o077)
    grant=json.loads((c/'grant.json').read_text());a,b=v.validate_grant(c,grant,args.grant_sha)
    outer=v.validate_outer(c,args.grant_sha,grant,args.launch_utc,args.outer_cap)
    root=os.getpid();parent=os.getppid();group=os.getpgrp()
    # Actual parent timeout must be independently launched and must own a dedicated group.
    v.need(group==parent and read_cmdline(parent)==outer and (P('/proc')/str(parent)/'exe').resolve()==P(v.WATCHDOG['path']).resolve(),'actual isolated timeout parent')
    v.need(v.exact(dict(os.environ),grant['env']) and os.sched_getaffinity(0)=={grant['cpu']} and P.cwd()==c,'actual clean root environment/affinity/cwd')
    launch=v.utc(args.launch_utc);started=now()
    v.need(launch<=started<=b and (started-launch).total_seconds()<=2,'actual launch delayed')
    deadline=Deadline(b,launch,args.outer_cap);deadline.check()
    prepare_subreaper();v.need(not descendants(proc_snapshot(),root),'runner already has descendants')
    signal.signal(signal.SIGTERM,handle_stop);signal.signal(signal.SIGINT,handle_stop)
    # File size ceiling supplements live total scratch guard. No external writes or transfers.
    resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20))
    commands=[];rows=[];offlogs={}
    try:
        expected=stage_preflight(c,grant,args.grant_sha)
        chess=v.pinned_chess()
        write_json(c/'START.json',{'runner_pid':root,'outer_pid':parent,'group':group,'grant_sha':args.grant_sha,'lease':grant['identity'],'utc':stamp(started),'outer_argv':outer,'cpu':[grant['cpu']],'guard':fs_guard(c),'source':v.BASE,'original_suite':'FAIL_11_OF_12_UNCHANGED'})
        for name,p in v.records_for(c).items():
            deadline.check()
            tool=p['argv'][0];exe=P(shutil.which(tool)).resolve() if tool in v.TOOL_PINS else P(tool).resolve(strict=True)
            exesh=v.sha(exe)
            if tool in v.TOOL_PINS:v.need((str(exe),exesh)==v.TOOL_PINS[tool],'tool changed')
            stdin=None
            if p['stdin_sha'] is not None:
                stdin=('uci\nsetoption name EvalFile value '+str(v.NET_PATH)+'\nsetoption name Threads value 1\nisready\nquit\n').encode()
                v.need(v.digest(stdin)==p['stdin_sha'],'stdin plan mismatch')
                with (c/(name+'.stdin')).open('xb') as f:f.write(stdin)
            log=c/(name+'.log')
            append_json(c/'command-starts.jsonl',{'name':name,'argv':p['argv'],'cwd':p['cwd'],'utc':stamp(),'exe':str(exe),'exe_sha':exesh,'timeout_seconds':v.timeout_for(name)})
            with log.open('xb') as f:
                rc,pid,st,en=run_child(p['argv'],exe,p['cwd'],grant['env'],stdin,f,v.timeout_for(name),deadline,lambda:fs_guard(c),group)
                f.flush();os.fsync(f.fileno())
            if name=='candidate-futility-build':v.need(not (c/'candidate-build/test_futility_check').exists(),'failed futility compile left unexpected output')
            output=v.sha(p['output']) if p['output'] and rc==p['expected_exit'] else None
            cmd={'name':name,'argv':p['argv'],'cwd':p['cwd'],'exit':rc,'pid':pid,'started_utc':st,'ended_utc':en,'log_sha':v.sha(log),'output_sha':output,'stdin_sha':p['stdin_sha'],'exec_path':str(exe),'exec_sha':exesh,'timeout_seconds':v.timeout_for(name),'watchdog_policy':v.WATCHDOG['command_policy']}
            append_json(c/'command-results.jsonl',cmd)
            v.need(rc==p['expected_exit'],'unexpected actual exit '+name)
            v.validate_command_fields(cmd,p,name)
            gate_after(name,log.read_bytes(),c,rc,rows,offlogs,chess)
            commands.append(cmd)
        v.validate_tree_manifest(v.tree_manifest(c/'candidate'),expected)
        v.validate_rows(rows,offlogs,chess)
        v.need(not descendants(proc_snapshot(),root),'descendants at completion')
        with (c/'rows.jsonl').open('x') as f:
            for r in rows:f.write(v.canon(r)+'\n')
        deadline.check();guard=fs_guard(c)
        ended=stamp()
        rec={'schema':'AG03_ACTUAL_SOURCE_SPECIFIC_CANDIDATE_RECEIPT_V5','lease':grant['identity'],'source':v.BASE,'patch_sha':v.PATCH,'net_sha':v.NET,'profile':v.PROFILE,'fen_sha':v.FEN_SHA,'common_sha':v.COMMON_SHA,'driver_sha':v.DRIVER_SHA,'source_hashes':expected,'dependency':v.PIN['dep'],'e103_start_sha':v.START_SHA,'e106_terminal_sha':v.E106_SHA,'commands':commands,'off_rows_sha':v.sha(c/'rows.jsonl'),'grant_sha':args.grant_sha,'runner_env':grant['env'],'runner_sha':grant['runner_sha'],'runner_started_utc':stamp(started),'runner_ended_utc':ended,'runner_watchdog_argv':outer,'runner_cpu':[grant['cpu']],'launch_utc':args.launch_utc,'outer_cap':args.outer_cap,'runner_pid':root,'outer_pid':parent,'start_sha':v.sha(c/'START.json'),'command_starts_sha':v.sha(c/'command-starts.jsonl'),'command_results_sha':v.sha(c/'command-results.jsonl')}
        v.validate_lease(c,grant,args.grant_sha,rec)
        write_json(c/'receipt.json',rec)
        deadline.check()
        write_json(c/'TERMINAL.json',{'status':'COLLECTED_NOT_INDEPENDENTLY_VERIFIED','commands':len(commands),'off_rows':len(rows),'receipt_sha':v.sha(c/'receipt.json'),'utc':stamp(),'guard':guard,'original_suite':'FAIL_11_OF_12_UNCHANGED','games':0,'elo':None})
        return 0
    except BaseException as e:
        # Keep raw partial command logs plus explicit failed terminal. No result or retry.
        signal.signal(signal.SIGTERM,signal.SIG_IGN);signal.signal(signal.SIGINT,signal.SIG_IGN)
        cleaned=cleanup(root)
        if not (c/'TERMINAL.json').exists():
            write_json(c/'TERMINAL.json',{'status':'FAIL_CLOSED','reason':str(e),'descendants_reaped':cleaned,'commands_completed':len(commands),'utc':stamp(),'original_suite':'FAIL_11_OF_12_UNCHANGED','games':0,'elo':None})
        return 1
def launch_vector(c,grant,grant_sha,launch):
    cap=math.floor((v.utc(grant['deadline_utc'])-v.utc(launch)).total_seconds())-v.WATCHDOG['kill_after_seconds']
    outer=v.validate_outer(c,grant_sha,grant,launch,cap)
    # env -i ensures inherited shell credentials, library injection and Python settings
    # never reach the worker. taskset and timeout binaries are independently pinned.
    argv=['/usr/bin/env','-i',*[k+'='+val for k,val in sorted(grant['env'].items())],'/usr/bin/taskset','-c',str(grant['cpu']),*outer]
    return cap,outer,argv
def root_launch():
    parser=argparse.ArgumentParser()
    parser.add_argument('--launch-root',action='store_true',required=True);parser.add_argument('--grant-sha',required=True)
    args=parser.parse_args();c=P(__file__).absolute().parent
    os.umask(0o077)
    grant=json.loads((c/'grant.json').read_text())
    v.validate_grant(c,grant,args.grant_sha)
    v.need(c.parent==P('/tmp') and c.resolve()==c and c.is_dir()and not(c.stat().st_mode&0o077),'dedicated private scratch root')
    v.need(grant['cpu'] in os.sched_getaffinity(0),'assigned CPU unavailable')
    fs_guard(c);os.chdir(c)
    launch=stamp();cap,outer,argv=launch_vector(c,grant,args.grant_sha,launch)
    # Root independently observes this stdout line AND actual START / terminal.
    # This is not authorization: the root must establish owner authority before invocation.
    print(v.canon({'kind':'ROOT_LAUNCH','grant_sha':args.grant_sha,'lease':grant['identity'],'pid':os.getpid(),'launch_utc':launch,'outer_cap':cap,'outer_argv':outer,'cpu':[grant['cpu']],'original_suite':'FAIL_11_OF_12_UNCHANGED'}),flush=True)
    os.execve('/usr/bin/env',argv,{})
if __name__=='__main__':raise SystemExit(root_launch() if '--launch-root' in sys.argv else main())

