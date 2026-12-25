"""Follow-up to C001: new per-process CPU time metric, longer fixed work, A/A control, no Elo."""
import pathlib,sys,os,time,json,math,hashlib
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'BT-C-001'))
from benchmark import Engine,opts,fens,sha,summary
assert sha(P.parent/'BT-C-001/base/build/blackthink')=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
assert sha(P.parent/'BT-C-001/candidate/build/blackthink')=='53681da99cdd561d5d9002cb5f67429aa6787cf6511b126924e44272c20335e6'
def ticks(e):
 # /proc/PID/stat utime+stime of process thread group; counts actual CPU time, not wait time.
 s=pathlib.Path(f'/proc/{e.p.pid}/stat').read_text().rsplit(')',1)[1].split()
 return int(s[11])+int(s[12])
if __name__=='__main__':
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 a=Engine('base',opts);b=Engine('candidate',opts);cpuab=[];cpuaa=[];wallab=[];wallaa=[]
 try:
  with (P/'timing.jsonl').open('w') as f:
   for i in range(32,48):
    seq=[a,b,a,a] if i%2==0 else [a,a,b,a]
    times=[];cpus=[];results=[]
    for e in seq:
     before=ticks(e);r,t=e.search(fens[i],2000000);after=ticks(e);assert after>before
     cpus.append(after-before);times.append(t);results.append(r)
    assert all(r==results[0] for r in results)
    ab=(0,1) if i%2==0 else (3,2);aa=(2,3) if i%2==0 else (0,1)
    for arr,val in [(cpuab,cpus),(wallab,times)]:arr.append(math.log(val[ab[0]]/val[ab[1]]))
    for arr,val in [(cpuaa,cpus),(wallaa,times)]:arr.append(math.log(val[aa[0]]/val[aa[1]]))
    f.write(json.dumps({'i':i,'sequence':'ABAA' if i%2==0 else 'AABA','cpu_ticks':cpus,'wall_ns':times,'result':results[0][-2:]})+'\n');f.flush();print('PAIR',i,cpus,flush=True)
 finally:a.close();b.close()
 report={'job_id':'BT-C-002','seed_fen_indices':[32,47],'nodes_per_go':2000000,'cpu_ticks_per_sec':os.sysconf('SC_CLK_TCK'),'cpu_ab':summary(cpuab),'cpu_aa':summary(cpuaa),'wall_ab':summary(wallab),'wall_aa':summary(wallaa),'timing_sha256':sha(P/'timing.jsonl'),'all_full_uci_parity':True,'elo_claim':False,'notes':'CPU group time includes tiny UCI reset overhead, not scheduler waiting; wall time retained; shared frequency/host variability not eliminated. No independent timed Elo.'}
 (P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps(report),flush=True)
