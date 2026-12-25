#!/usr/bin/env python3
"""Actual DOT-only isolated technical gate. No Codespaces variable/fake remote branch.
Only with explicit coordinator HOST lease; /tmp distinct tmpfs only. No workspace heavy writes.
"""
import argparse,datetime,hashlib,json,os,pathlib,re,resource,shutil,signal,socket,subprocess,sys,time,types
P=pathlib.Path
BASE='39f631be163c849088ffe4aa9b77fdf59b7fd0fe'
NET='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
PATCH='7318c492df956bc8f5452d4e7c1ddba3487c48aee4c0c363bc4ed2f910aaa249'
COMMON='e78eabf8573445072daa367422f886c1181de036b2f7d3eb5a6b1ec41418a2a7'
SOURCE_RECEIPT='b9d2eb9dbdb74f5832a0d16e7f75524076cd8333deabc6c54731b29762908fd6'
CHANGED={'search.cpp':'94ea0672b91cea3ce2bd013c5d0f41439773ffab95e46d39f26adbcb2824511f','search.hpp':'75fc7cfaa3c9919dced09a8a866efa3220e26f730204ca43e7156c2546bb1d64','uci.cpp':'cb4e510b4948bf3e815e1cfb1d8e4499a03eaff8a6d60497eedce976af8aab3c'}
CORE=['position','movegen','eval','search','see','tt','uci','nnue','sha256','evaluator']
COMPILED_TESTS=['test_perft','test_search','test_uci','test_nnue','test_nnue_kb','test_nnue_mirror','test_tt_halfmove','test_n6_correctness']
WORKSPACE_FLOOR=3050000000
TMP_CAP=96*1024**2
MEM_START=3*1024**3
MEM_RUNNING=2*1024**3
AS_CAP=3*1024**3
NNUE_TIMEOUT=300

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb')as f:
        for x in iter(lambda:f.read(1<<20),b''):h.update(x)
    return h.hexdigest()
def gitblob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def distinct_tmpfs(tmp_dev,workspace_dev,findmnt_output):
    # Nested mount namespaces may print the identical filesystem type twice.
    types=[line.strip() for line in findmnt_output.splitlines() if line.strip()]
    return tmp_dev!=workspace_dev and bool(types) and all(t=='tmpfs' for t in types)
def availmem():
    for l in P('/proc/meminfo').read_text().splitlines():
        if l.startswith('MemAvailable:'):return int(l.split()[1])*1024
    raise RuntimeError('MemAvailable unavailable')
def free(p):
    s=os.statvfs(p);return s.f_bavail*s.f_frsize
def usage(p):return sum(f.stat().st_blocks*512 for f in p.rglob('*')if f.is_file()and not f.is_symlink())
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--workspace',type=P,required=True);a.add_argument('--out',type=P,required=True);a.add_argument('--lease',required=True)
    a.add_argument('--stage',choices=['baseline','candidate'],required=True);a.add_argument('--baseline-receipt',type=P)
    a.add_argument('--common',type=P,required=True);a.add_argument('--bundle',type=P,required=True);a.add_argument('--bundle-sha',required=True)
    z=a.parse_args();w=z.workspace.resolve(strict=True);out=z.out.absolute()
    need(not os.environ.get('CODESPACES') and not os.environ.get('CODESPACE_NAME'),'not Dot host (Codespaces env detected)')
    need(re.fullmatch(r'DOT-[A-Za-z0-9-]+',z.lease),'Dot lease format')
    need(out.parent==P('/tmp') and not out.exists() and not out.is_symlink(),'fresh direct /tmp directory only')
    need(distinct_tmpfs(os.stat('/tmp').st_dev,os.stat(w).st_dev,subprocess.check_output(['findmnt','-no','FSTYPE','--target','/tmp'],text=True,timeout=10)),'/tmp not separate tmpfs')
    need(free(w)>=WORKSPACE_FLOOR and free('/tmp')>=512*1024**2 and availmem()>=MEM_START,'initial memory/disk gate')
    need((z.stage=='candidate')==bool(z.baseline_receipt),'candidate needs exact baseline receipt')
    need(sha(z.common)==COMMON,'common V2 script SHA mismatch');need(sha(z.bundle)==z.bundle_sha,'test bundle SHA mismatch')
    common=types.ModuleType('ag03_common');exec(compile(z.common.read_text(),'common','exec'),common.__dict__)
    bundle=json.loads(z.bundle.read_text());need(bundle['schema']=='AG03_DOT_EXACT_LOCAL_INPUTS_V1' and bundle['base']==BASE and bundle['source_receipt_sha']==SOURCE_RECEIPT and len(bundle['files'])==17,'test bundle identity')
    local=w/'bt-feature-audit/max'
    source_receipt=w/'compute-coordinator-20261225/BT-A-018/package/source/SOURCE-RECEIPT.json'
    patch=w/'day25-expansion/agent03-upper-hint/TT-UPPER-HINT.patch'
    net=w/'gen17-recovery/gen13-c0.bnn'
    need(sha(source_receipt)==SOURCE_RECEIPT and sha(patch)==PATCH and sha(net)==NET,'exact source/patch/net identity')
    source_info=json.loads(source_receipt.read_text());need(source_info['ref']==BASE and len(source_info['actual_git_blob_matches'])==22,'source receipt count/ref')
    inputs={}
    for e in source_info['actual_git_blob_matches']:
        p=local/e['p'];need(p.is_file() and not p.is_symlink() and e['match'] is True,'local source missing')
        data=p.read_bytes();need(gitblob(data)==e['remote'],'local source mismatch '+e['p']);inputs[e['p']]=data
    for name,e in bundle['files'].items():
        p=local/name;data=p.read_bytes() if e.get('existing') else e['content'].encode()
        need(gitblob(data)==e['git_blob'],'test input mismatch '+name);inputs[name]=data
    input_sha={f:hashlib.sha256(a).hexdigest()for f,a in inputs.items()}
    py=P(sys.executable).absolute();cpus=sorted(os.sched_getaffinity(0));need(cpus,'CPU affinity unavailable');os.sched_setaffinity(0,{cpus[0]})
    # Subprocess resources are bounded; baseline and candidate use identical caps.
    # Do not mutate test vectors, disable any cases or reduce node/depth requirements.
    stacksoft,stackhard=resource.getrlimit(resource.RLIMIT_STACK)
    need(stackhard==resource.RLIM_INFINITY or stackhard>=64*1024**2,'64MiB test stack unavailable')
    resource.setrlimit(resource.RLIMIT_STACK,(64*1024**2,stackhard))
    assoft,ashard=resource.getrlimit(resource.RLIMIT_AS)
    need(ashard==resource.RLIM_INFINITY or ashard>=AS_CAP,'3GiB process AS limit unavailable')
    resource.setrlimit(resource.RLIMIT_AS,(AS_CAP,ashard))
    fsoft,fhard=resource.getrlimit(resource.RLIMIT_FSIZE);limit=64*1024**2
    need(fhard==resource.RLIM_INFINITY or fhard>=limit,'file cap unavailable')
    resource.setrlimit(resource.RLIMIT_FSIZE,(limit,fhard))
    os.environ.update({'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':str(w/'gen17-night/deps'),
                       'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
    out.mkdir(mode=0o700);(out/'tmp').mkdir(mode=0o700);os.environ['TMPDIR']=str(out/'tmp')
    start=time.monotonic(); deadline=start+(450 if z.stage=='baseline' else 570)
    utc=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
    remaining=lambda:max(1,int(deadline-time.monotonic()))
    pg=None
    baseline_dir=None
    if z.stage=='candidate':
        baseline_dir=z.baseline_receipt.absolute().parent
        need(baseline_dir.parent==P('/tmp') and baseline_dir.is_dir() and not baseline_dir.is_symlink(),'prior baseline must be dedicated direct /tmp directory')
    def kill(pg,sig):
        if pg:
            try:os.killpg(pg,sig)
            except ProcessLookupError:pass
    def term(sig,frame):
        kill(pg,signal.SIGKILL);raise SystemExit(124)
    signal.signal(signal.SIGTERM,term);signal.signal(signal.SIGINT,term)
    def guard():
        need(time.monotonic()<deadline and free(w)>=WORKSPACE_FLOOR and free('/tmp')>=256*1024**2 and availmem()>=MEM_RUNNING and (usage(out)+(usage(baseline_dir) if baseline_dir else 0))<=TMP_CAP,'resource/wall floor')
    def run(name,cmd,cwd=out,cap=None,allowed=False,inp=None):
        nonlocal pg
        guard();log=out/(name+'.log');need(not log.exists(),'log exists '+name)
        with log.open('xb') as f:
            p=subprocess.Popen([str(x) for x in cmd],cwd=cwd,stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
            pg=p.pid
            job_deadline=min(deadline,time.monotonic()+(cap or 99999))
            try:
                if inp is not None:p.stdin.write(inp);p.stdin.close()
                while p.poll() is None:
                    guard()
                    if time.monotonic()>=job_deadline:raise subprocess.TimeoutExpired(cmd,cap or remaining())
                    try:p.wait(timeout=min(2,max(.05,job_deadline-time.monotonic())))
                    except subprocess.TimeoutExpired:continue
                rc=p.returncode
            except subprocess.TimeoutExpired:
                kill(pg,signal.SIGTERM)
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:kill(pg,signal.SIGKILL);p.wait()
                f.write(b'\nTIMEOUT\n');rc=124
            except BaseException:
                kill(pg,signal.SIGKILL);p.wait();f.write(b'\nRESOURCE_OR_SIGNAL_BLOCK\n');raise
            finally:kill(pg,signal.SIGKILL);pg=None
        print(name,rc,sha(log),flush=True);guard()
        if not allowed:need(rc==0,name+' failed')
        return rc,log.read_text(errors='replace')
    meta={'schema':'AG03_DOT_LOCAL_START_V1','lease':z.lease,'stage':z.stage,'pid':os.getpid(),'host':socket.gethostname(),'utc':utc(),
          'host_kind':'DOT_LOCAL_TMPFS','workspace_free':free(w),'tmp_free':free('/tmp'),'memory_available':availmem(),'cpu':cpus[0],
          'scratch_cap':TMP_CAP,'workspace_floor':WORKSPACE_FLOOR,'runner_sha':sha(P(__file__)),'common_sha':COMMON,
          'bundle_sha':sha(z.bundle),'base':BASE,'net_sha':NET,'patch_sha':PATCH,'input_sha':input_sha,'nnue_timeout_s':NNUE_TIMEOUT,'process_budget_s':450 if z.stage=='baseline' else 570}
    (out/'START.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n');print('ACTUAL_DOT_START',json.dumps(meta,sort_keys=True),flush=True)
    _,txt=run('dependency-preflight',[py,'-B','-c',common.DEP_CHECK],cap=15);dep=json.loads(txt)
    need(dep['chess_version']=='1.11.2' and dep['chess_files']['__init__.py']=='1fde6a8e932508d14b31f6a584497b49c2969fc3c7cdc675347f819f0d667a5b','existing chess package identity mismatch')
    _,compiler=run('compiler',['g++','--version'],cap=5)
    dep['compiler_version']=compiler;dep['flags']=['-std=c++20','-O3','-DNDEBUG','-mavx2','-mbmi2','-pthread','-Wall','-Wextra']
    (out/'dependency.json').write_text(json.dumps(dep,sort_keys=True,indent=2)+'\n')
    flags=['g++',*dep['flags']]
    sources={};builds={};regress={};manifests={}
    def manifest(src):return {f:sha(src/f) for f in inputs}
    def arm_prepare(arm):
        src=out/arm;src.mkdir(mode=0o700)
        for f,data in inputs.items():
            p=src/f;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        need(manifest(src)==input_sha,'initial materialization mismatch')
        if arm=='candidate':
            run(arm+'-patch',['patch','--batch','--forward','-p1','-i',patch],cwd=src)
            expected=dict(input_sha)
            for f,hs in CHANGED.items():expected['src/'+f]=hs
            need(manifest(src)==expected,'candidate changed outside exact patch')
        manifests[arm]=manifest(src);b=out/(arm+'-build');b.mkdir(mode=0o700);sources[arm]=src;builds[arm]=b
        inc=['-I'+str(src/'src'),'-I'+str(src/'tests')]
        objects=[]
        for f in CORE:
            obj=b/(f+'.o');run(arm+'-compile-'+f,[*flags,*inc,'-c',src/'src'/(f+'.cpp'),'-o',obj],cap=45);objects.append(obj)
        lib=b/'libbt_core.a';run(arm+'-archive',['ar','rcs',lib,*objects],cap=10)
        run(arm+'-link-blackthink',[*flags,*inc,src/'src/main.cpp',lib,'-o',b/'blackthink'],cap=40)
        for f in COMPILED_TESTS:run(arm+'-link-'+f,[*flags,*inc,src/'tests'/(f+'.cpp'),lib,'-o',b/f],cap=60)
        # Exact fixture unmodified. If local compiler has known stdlib access macro collision,
        # prepend only the standard header before fixture's private/public macro; run all assertions.
        rc,txt=run(arm+'-futility-build',[*flags,*inc,src/'tests/test_futility_check.cpp',lib,'-o',b/'test_futility_check'],cap=40,allowed=True)
        repair='NONE'
        if rc:
            need('sstream:' in txt and '__xfer_bufptrs' in txt and 'redeclared with different access' in txt and 'test_futility_check.cpp' in txt,'unknown fixture compile failure')
            run(arm+'-futility-preinclude-sstream',[*flags,*inc,'-include','sstream',src/'tests/test_futility_check.cpp',lib,'-o',b/'test_futility_check'],cap=40)
            repair='TEST_ONLY_PREINCLUDE_SSTREAM'
        mapping={
            'perft':[b/'test_perft'],'search':[b/'test_search'],'parse_root_trace':[py,'-B',src/'tests/test_parse_root_trace.py'],
            'search_trace_compare':[py,'-B',src/'tests/test_search_trace_compare.py'],'futility_check':[b/'test_futility_check'],
            'uci':[b/'test_uci'],'see':[py,'-B',src/'tests/test_see.py',b/'blackthink','400'],
            'nnue':[b/'test_nnue',b],'nnue_kb':[b/'test_nnue_kb'],'nnue_mirror':[b/'test_nnue_mirror'],
            'tt_halfmove':[b/'test_tt_halfmove'],'n6_correctness':[b/'test_n6_correctness',src/'tests/n6_see_mate_fixtures.txt']}
        need(set(mapping)==set(common.TESTS),'normal 12 test mapping mismatch')
        results={}
        for name in common.NORMAL:
            rc,txt=run(arm+'-test-'+name,mapping[name],cwd=b,cap=45)
            results[name]={'exit':rc,'log_sha':sha(out/(arm+'-test-'+name+'.log'))}
        need(remaining()>=NNUE_TIMEOUT+10,'insufficient budget for full original NNUE test')
        rc,txt=run(arm+'-test-nnue',mapping['nnue'],cwd=b,cap=NNUE_TIMEOUT)
        need('all NNUE tests passed' in txt,'full NNUE terminal marker missing')
        results['nnue']={'exit':rc,'log_sha':sha(out/(arm+'-test-nnue.log'))}
        need(set(results)==set(common.TESTS) and all(v['exit']==0 for v in results.values()),'normal suite not complete PASS')
        cmd=('uci\nsetoption name EvalFile value '+str(net)+'\nsetoption name Threads value 1\nisready\nquit\n').encode()
        _,txt=run(arm+'-real-uci',[b/'blackthink'],inp=cmd,cap=10)
        need('EvalFile loaded: hidden 512' in txt and 'readyok' in txt,'own net UCI fail')
        if arm=='candidate':need('option name TTUpperHint type spin default 0 min 0 max 1' in txt,'candidate switch mismatch')
        need(manifest(src)==manifests[arm],'source changed during tests')
        regress[arm]={'futility_fixture':repair,'tests':results,'engine_sha':sha(b/'blackthink'),'lib_sha':sha(lib)}
    if z.stage=='baseline':
        arm_prepare('base')
        b=builds['base']
        filelist=[b/'libbt_core.a',b/'blackthink',b/'test_futility_check',*[b/x for x in COMPILED_TESTS]]
        receipt={'schema':'AG03_DOT_LOCAL_BASELINE_GATE_V1','status':'FULL_12_NORMAL_TESTS_PASS','meta':meta,'dep':dep,'regression':regress['base'],
          'source_manifest':manifests['base'],'build_sha':{str(p.relative_to(out)):sha(p)for p in filelist},
          'all_log_sha':{p.name:sha(p)for p in out.glob('*.log')},'start_sha':sha(out/'START.json'),
          'actual_workspace_free':free(w),'elapsed_s':time.monotonic()-start,'utc':utc(),'games':0,'elo':None}
        (out/'BASELINE-GATE.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
        print('ACTUAL_DOT_BASELINE_GATE',json.dumps(receipt,sort_keys=True),flush=True);return
    gatep=z.baseline_receipt.absolute();need(gatep.is_file() and not gatep.is_symlink(),'baseline receipt unavailable')
    old=gatep.parent;gate=json.loads(gatep.read_text())
    need(gate['schema']=='AG03_DOT_LOCAL_BASELINE_GATE_V1' and gate['status']=='FULL_12_NORMAL_TESTS_PASS','baseline not complete PASS')
    # Both stage receipts pinned to actual local host/cpu/net/inputs/dependency/runner, no fabricated Codespace ID.
    for field in ('host','host_kind','cpu','runner_sha','common_sha','bundle_sha','base','net_sha','patch_sha','input_sha','nnue_timeout_s'):
        need(gate['meta'][field]==meta[field],'baseline identity mismatch '+field)
    need(gate['dep']==dep and gate['start_sha']==sha(old/'START.json'),'baseline dep or start mismatch')
    expected_build={'base-build/'+x for x in [*COMPILED_TESTS,'libbt_core.a','blackthink','test_futility_check']}
    need(set(gate['build_sha'])==expected_build,'baseline build coverage')
    required_logs={'base-test-'+x+'.log' for x in common.TESTS}|{'base-real-uci.log','dependency-preflight.log','compiler.log','base-futility-build.log'}
    need(required_logs<=set(gate['all_log_sha']),'baseline log coverage')
    for f,hs in {**gate['build_sha'],**gate['all_log_sha']}.items():
        p=old/f;need(p.is_file() and not p.is_symlink() and sha(p)==hs,'baseline artifact mismatch '+f)
    b=old/'base-build';src=old/'base';need(manifest(src)==gate['source_manifest']==input_sha,'baseline full source mismatch')
    results=gate['regression']['tests'];need(set(results)==set(common.TESTS) and all(v['exit']==0 for v in results.values()),'baseline test result incomplete')
    for name,r in results.items():need(r['log_sha']==sha(old/('base-test-'+name+'.log')),'baseline test log SHA mismatch '+name)
    need('all NNUE tests passed' in (old/'base-test-nnue.log').read_text(),'prior full NNUE receipt not complete')
    need('EvalFile loaded: hidden 512' in (old/'base-real-uci.log').read_text(),'prior actual own net not verified')
    sources['base']=src;builds['base']=b;regress['base']=gate['regression']
    arm_prepare('candidate')
    need(regress['base']['futility_fixture']==regress['candidate']['futility_fixture'],'fixture compile mode mismatch')
    drivers={}
    for arm,src in sources.items():
        diag=out/(arm+'-diag.cpp');diag.write_text(common.instrument(src/'src/search.cpp',arm=='candidate'))
        drv=out/(arm+'-driver.cpp');drv.write_text(common.DRIVER);exe=out/(arm+'-diag')
        f=['g++','-std=c++20','-O2','-DNDEBUG','-mavx2','-mbmi2','-pthread','-I'+str(src/'src')]
        if arm=='candidate':f+=['-DAG03_CANDIDATE']
        run(arm+'-diag-link',[*f,diag,drv,builds[arm]/'libbt_core.a','-o',exe],cap=60);drivers[arm]=exe
    rows=[]
    def lookup(arm,mode,n,i):
        _,txt=run(f'search-{n}-{i:02d}-{arm}-{mode}',[drivers[arm],net,n,mode,common.FENS[i]],cap=12)
        rs=[x for x in txt.splitlines()if x.startswith('RESULT\t')];cs=[x for x in txt.splitlines()if x.startswith('COUNTS\t')]
        need(len(rs)==len(cs)==1,'bad diagnostic output')
        r=rs[0].split('\t')[1:];c=list(map(int,cs[0].split('\t')[1:]));need(len(c)==5 and int(r[0])<=n,'counter/node cap')
        if mode==0:need(not any(c),'OFF activation leak')
        row={'arm':arm,'mode':mode,'nodes_limit':n,'fen_id':i,'result':r,'counts':c};rows.append(row)
        with (out/'rows.jsonl').open('a')as f:f.write(json.dumps(row,sort_keys=True)+'\n')
        return r,c
    for i in range(24):
        r0,_=lookup('base',0,50000,i);r1,_=lookup('candidate',0,50000,i);need(r0==r1,'OFF parity '+str(i))
    print('ACTUAL_DOT_OFF_PARITY 24/24',flush=True)
    diffs=0;tot=[0]*5
    for i in range(24):
        r0,_=lookup('candidate',0,200000,i);r1,c=lookup('candidate',1,200000,i)
        diffs+=r0!=r1;tot=[x+y for x,y in zip(tot,c)]
    verdict={'schema':'AG03_DOT_LOCAL_TECHNICAL_GATE_V1','status':'TECHNICAL_ACTIVATION_GATE_PASS' if tot[1]>=100 and diffs>=6 else 'TECHNICAL_ACTIVATION_GATE_FAIL',
      'off_parity':24,'actual_technical_searches':len(rows),'actual_nodes':sum(int(x['result'][0])for x in rows),'natural_accepted_hints':tot[1],
      'natural_passed_hints':tot[0],'natural_conservative_probed_hints':tot[2],'natural_legal_order_hints':tot[3],'natural_iir_bypass_hints':tot[4],
      'tree_or_output_differences':diffs,'baseline_gate_sha':sha(gatep),'rows_sha':sha(out/'rows.jsonl'),'normal_12_tests_each_pass':True,
      'regressions':regress,'workspace_free_bytes':free(w),'tmp_allocated_bytes':usage(out)+usage(old),'elapsed_s':time.monotonic()-start,'utc':utc(),'games':0,'elo':None}
    (out/'TERMINAL.json').write_text(json.dumps(verdict,sort_keys=True,indent=2)+'\n')
    print('ACTUAL_DOT_TERMINAL',json.dumps(verdict,sort_keys=True),flush=True)
if __name__=='__main__':main()
