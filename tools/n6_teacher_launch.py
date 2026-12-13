#!/usr/bin/env python3
"""Resolve candidate from original match log, independently replay its decision,
pin frozen artifacts and launch the 5M pilot with the actual search switches.
No process termination, no silent fallback to a different net.
"""
import argparse, ast, hashlib, importlib.util, json, re, subprocess, sys
from pathlib import Path

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def read_log(path):
    data=path.read_bytes()
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):return data.decode('utf-16')
    return data.decode('utf-8-sig')

def match_options(log):
    matches=[]
    for line in log.splitlines():
        if not line.startswith('candidate '):continue
        parsed=None
        for match in re.finditer(r'\s\[',line):
            try:lst=ast.literal_eval(line[match.start()+1:])
            except (ValueError,SyntaxError):continue
            if isinstance(lst,list) and all(isinstance(x,str) and '=' in x for x in lst):
                parsed=(line[len('candidate '):match.start()].strip(),lst);break
        if not parsed:raise ValueError('unrecognized candidate header; do not infer teacher from filename')
        matches.append(parsed)
    if not matches or any(m!=matches[0] for m in matches):raise ValueError('missing or conflicting candidate headers')
    engine,items=matches[0];opts={}
    for item in items:
        k,v=item.split('=',1)
        if k in opts:raise ValueError('duplicate match option: '+k)
        opts[k]=v
    if not opts.get('EvalFile'):raise ValueError('match has no explicit EvalFile')
    return engine,opts

def resolve(logfile,state,runner,cwd,match_engine_sha,match_net_sha):
    log=read_log(logfile);ep,opts=match_options(log)
    engine=(cwd/ep.strip('"')).resolve()
    net=(cwd/opts['EvalFile'].strip('"')).resolve()
    allowed=[match_net_sha] if isinstance(match_net_sha,str) else match_net_sha
    actual_net_sha=sha(net)
    if sha(engine)!=match_engine_sha.lower() or actual_net_sha not in {h.lower() for h in allowed}:
        raise ValueError('candidate artifact differs from frozen match hash')
    regs=re.findall(r'SPRT elo0=([^ ]+) elo1=([^ ]+) alpha=([^ ]+) beta=([^ ]+) min_pairs=(\d+)',log)
    if not regs or any(r!=regs[0] for r in regs):raise ValueError('ambiguous registered SPRT')
    if not re.search(r'^verdict: H1 accepted \(PASS\)',log,re.M):raise ValueError('no final H1')
    el0,el1,alpha,beta=map(float,regs[0][:4]);minimum=int(regs[0][4])
    if (el0,el1,alpha,beta)!=(-10.0,0.0,0.05,0.05):raise ValueError('unexpected SPRT criteria for N5.1')
    rows={}
    for line in state.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        r=json.loads(line);i=r['idx'];v=r['penta']
        points=r['game_points']
        if type(i)!=int or i<0 or i in rows or type(v)!=int or v not in range(5) or len(points)!=2 or any(x not in (0,.5,1) for x in points) or v!=sum(points)*2:
            raise ValueError('bad pair record')
        if r.get('forfeits'):raise ValueError('match includes forfeits')
        rows[i]=v
    if not rows or sorted(rows)!=list(range(len(rows))):raise ValueError('non-contiguous pair state')
    spec=importlib.util.spec_from_file_location('frozen_sprt_runner',runner)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    verdict,n,llr,contiguous=module.ordered_decision(rows,el0,el1,alpha,beta,minimum)
    if verdict!='H1 accepted (PASS)' or contiguous!=len(rows):raise ValueError('independent ordered replay did not pass')
    if opts.get('Threads','1')!='1' or opts.get('OwnBook','false').lower()!='false':
        raise ValueError('unexpected teacher threads/book')
    params=[];omitted={}
    for key,value in opts.items():
        if key in ('EvalFile','Threads','Hash','OwnBook'):continue
        if key in ('Move Overhead','SyzygyPath','SyzygyProbeLimit','Syzygy50MoveRule','Ponder'):
            omitted[key]=value;continue
        if value.lower() in ('true','false'):value='1' if value.lower()=='true' else '0'
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',key) or not re.fullmatch(r'-?\d+',value):raise ValueError('unsupported option: '+key)
        params.append(key+'='+value)
    hash_mb=int(opts.get('Hash','16'))
    if not 1<=hash_mb<=256:raise ValueError('invalid teacher hash size')
    return dict(matched_engine=str(engine),matched_engine_sha256=match_engine_sha.lower(),
                net=str(net),net_sha256=actual_net_sha,search_params=sorted(params),
                omitted_uci_options=omitted,hash_mb=hash_mb,pairs=len(rows),decision_pair=n,llr=llr,
                match_log_sha256=sha(logfile),match_state_sha256=sha(state),sprt_runner_sha256=sha(runner),
                decision=verdict,scope='noninferiority match; native teacher build and soft search independently qualified')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('match-log','state','sprt-runner','match-cwd','native-engine','exclude-keys','root','out'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    for name in ('match-engine-sha','native-engine-sha'):
        p.add_argument('--'+name,required=True,help='SHA of frozen artifact from archive, not guessed from its name')
    p.add_argument('--match-net-sha',action='append',required=True,help='known frozen candidate net hash; repeat for allowed archived nets')
    p.add_argument('--workers',type=int,default=12,choices=range(1,17))
    p.add_argument('--execute',action='store_true')
    p.add_argument('--exclusive-cpu-confirmed',action='store_true')
    p.add_argument('--native-build-confirmed',action='store_true',help='equivalence of build/source and explicitly accepted node/TB differences')
    a=p.parse_args()
    receipt=resolve(a.match_log,a.state,a.sprt_runner,a.match_cwd,a.match_engine_sha,a.match_net_sha)
    if sha(a.native_engine)!=a.native_engine_sha.lower():p.error('native binary hash mismatch')
    receipt['native_engine_sha256']=a.native_engine_sha.lower()
    root=a.root/('teacher-'+receipt['net_sha256'][:12]+'-'+receipt['native_engine_sha256'][:12])
    # Different teacher or binary cannot accidentally extend the same campaign.
    dest=a.out/root.name
    cmd=[sys.executable,'-u',str(Path(__file__).with_name('n6_pilot5.py')),
         '--engine',str(a.native_engine),'--net',receipt['net'],'--expected-engine-sha',a.native_engine_sha,
         '--expected-net-sha',receipt['net_sha256'],'--root',str(root),'--out',str(dest),
         '--exclude-keys',str(a.exclude_keys),'--workers',str(a.workers),'--hash',str(receipt['hash_mb']),
         '--profile','spike-narrow','--percent','15','--exclusive-cpu-confirmed','--owner-approved-datagen']
    for param in receipt['search_params']:cmd+=['--teacher-param',param]
    print(json.dumps(dict(receipt=receipt,command=cmd,execute=a.execute),indent=2),flush=True)
    if not a.execute:return
    if not(a.exclusive_cpu_confirmed and a.native_build_confirmed):p.error('CPU and native build qualification required')
    dest.mkdir(parents=True,exist_ok=True)
    proof=dest/'teacher-receipt.json'
    if proof.exists():
        if json.loads(proof.read_text())!=receipt:raise ValueError('teacher receipt changed')
    else:
        with proof.open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
    subprocess.run(cmd,check=True)
if __name__=='__main__':main()
