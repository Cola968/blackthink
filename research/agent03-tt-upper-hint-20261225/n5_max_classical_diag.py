#!/usr/bin/env python3
"""N5 vs MAX default-classical provenance diagnostic; no candidate, no NNUE load, no game."""
import argparse,datetime,hashlib,json,os,pathlib,re,resource,signal,socket,subprocess,time
P=pathlib.Path
OLD='bb33250e94dbb794621753098b80a133ef0cef53'
MAX='39f631be163c849088ffe4aa9b77fdf59b7fd0fe'
PARTS=['940dfd84023be65264538bd905f69f3e5fac98dbae1b872d2fd94811a89bfd50','5d03e36c969aafbbc50a9b4ef8bf398d12a9c52dead58d345a69fcdb2ad3f55d']
REFERENCE_SHA='db50e066d14fc03ebd1838d166198a85b982a03a63b1ccf9335c52032440c59d'
REFERENCE=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 -> bestmove b1c3 score cp 26 nodes 2906","r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1 -> bestmove e2a6 score cp 41 nodes 7766","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1 -> bestmove b4f4 score cp 55 nodes 4353","r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1 -> bestmove c4c5 score cp -508 nodes 6628","rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8 -> bestmove d7c8q score cp 526 nodes 1246","r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10 -> bestmove c3d5 score cp 13 nodes 5916","r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3 -> bestmove d2d4 score cp 25 nodes 5418","6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1 -> bestmove d1d8 score mate 1 nodes 23","Nodes searched: 34256"]
CORE='position movegen eval search see tt uci nnue sha256 evaluator main'.split()
MAX_BINARY='c2f8ef2ae627113b5d6772ce7dd17a4bb52f98bbc7a8796a2ea0e178392ca32b'
MAX_START='35677d821d8b13b5caeb72e02290c41c2c79cf600cd5f3c822f6d4d556347497'
SRC_RECEIPT='b9d2eb9dbdb74f5832a0d16e7f75524076cd8333deabc6c54731b29762908fd6'
def need(x,msg):
    if not x:raise RuntimeError(msg)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb')as f:
        for x in iter(lambda:f.read(1<<20),b''):h.update(x)
    return h.hexdigest()
def blob(a):return hashlib.sha1(b'blob '+str(len(a)).encode()+b'\0'+a).hexdigest()
def free(p):
    x=os.statvfs(p);return x.f_bavail*x.f_frsize
def mem():
    return next(int(l.split()[1])*1024 for l in P('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:'))
def usage(p):return sum(f.stat().st_blocks*512 for f in p.rglob('*')if f.is_file()and not f.is_symlink())
def parse(txt):
    lines=txt.splitlines();need(len(lines)==11,'exact bench output shape')
    nodes=[]
    for i,line in enumerate(lines[:8]):
        prefix=REFERENCE[i].split(' -> ')[0]+' -> '
        need(line.startswith(prefix),'different FEN/order')
        m=re.fullmatch(r'bestmove [a-h][1-8][a-h][1-8][nbrq]? score (?:cp|mate) -?\d+ nodes (\d+)',line[len(prefix):])
        need(m,'malformed bench result '+line);nodes.append(int(m.group(1)))
    need(lines[8]=='Nodes searched: '+str(sum(nodes)),'nodes total mismatch')
    need(re.fullmatch(r'Time \(ms\): \d+',lines[9]) and re.fullmatch(r'NPS: \d+',lines[10]),'unexpected output footer')
    sig=hashlib.sha256(('\n'.join(lines[:9])+'\n').encode()).hexdigest()
    return {'lines':lines[:9],'nodes':sum(nodes),'signature_sha256':sig}
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--workspace',type=P,required=True);a.add_argument('--parts',nargs=2,type=P,required=True)
    a.add_argument('--out',type=P,required=True);a.add_argument('--lease',required=True)
    z=a.parse_args();w=z.workspace.resolve(strict=True);out=z.out.absolute()
    need(re.fullmatch(r'DOT-[A-Za-z0-9-]+',z.lease),'Dot specific diagnostic lease')
    need(not os.environ.get('CODESPACES') and not os.environ.get('CODESPACE_NAME'),'Dot only')
    need(out.parent==P('/tmp') and not out.exists() and not out.is_symlink(),'new direct tmpfs destination')
    fstype=[x.strip()for x in subprocess.check_output(['findmnt','-no','FSTYPE','--target','/tmp'],text=True,timeout=10).splitlines()if x.strip()]
    need(fstype and all(x=='tmpfs'for x in fstype) and os.stat('/tmp').st_dev!=os.stat(w).st_dev,'distinct tmpfs')
    need(free(w)>=3050000000 and free('/tmp')>=512*1024**2 and mem()>=3*1024**3,'disk/memory preflight')
    local=w/'bt-feature-audit/max';receipt=w/'compute-coordinator-20261225/BT-A-018/package/source/SOURCE-RECEIPT.json'
    need(sha(receipt)==SRC_RECEIPT,'MAX source receipt digest')
    rm=json.loads(receipt.read_text());need(rm['ref']==MAX and len(rm['actual_git_blob_matches'])==22,'MAX source manifest')
    maxfiles={x['p']:x['remote']for x in rm['actual_git_blob_matches']}
    for f,h in maxfiles.items():
        p=local/f;need(p.is_file()and not p.is_symlink()and blob(p.read_bytes())==h,'MAX exact blob '+f)
    e103=P('/tmp/AG03-DOT-BASELINE-V2-20261225');exe=e103/'base-build/blackthink'
    need(exe.is_file()and not exe.is_symlink()and sha(exe)==MAX_BINARY,'exact E103 executable no longer available')
    need(sha(e103/'START.json')==MAX_START,'E103 exact start')
    for f,h in maxfiles.items():need(blob((e103/'base'/f).read_bytes())==h,'E103 source mismatch '+f)
    inputs={}
    for i,p in enumerate(z.parts):
        need(sha(p)==PARTS[i],'source bundle digest mismatch')
        j=json.loads(p.read_text());need(j['schema']=='AG03_N5_EXACT_SOURCE_BUNDLE_DRAFT_V1' and j['old_ref']==OLD and j['max_ref']==MAX and j['index']==i+1,'old source bundle identity')
        for f,v in j['files'].items():
            need(f in maxfiles and f not in inputs,'unexpected/duplicate source file')
            raw=(local/f).read_bytes()if v.get('existing_exact_max')else v['content'].encode()
            need(blob(raw)==v['git_blob'],'N5 exact Git blob mismatch '+f);inputs[f]=raw
    need(set(inputs)==set(maxfiles),'22 exact source files required')
    cpus=sorted(os.sched_getaffinity(0));need(cpus,'CPU set');os.sched_setaffinity(0,{cpus[0]})
    for lim,soft in [(resource.RLIMIT_STACK,64*1024**2),(resource.RLIMIT_AS,3*1024**3),(resource.RLIMIT_FSIZE,32*1024**2)]:
        a0,h=resource.getrlimit(lim);need(h==resource.RLIM_INFINITY or h>=soft,'process cap unavailable');resource.setrlimit(lim,(soft,h))
    out.mkdir(mode=0o700);(out/'tmp').mkdir(mode=0o700);os.environ['TMPDIR']=str(out/'tmp');os.environ['OMP_NUM_THREADS']='1'
    start=time.monotonic();pg=None
    def kill(sig):
        if pg:
            try:os.killpg(pg,sig)
            except ProcessLookupError:pass
    def end(sig,frame):
        kill(signal.SIGKILL);raise SystemExit(124)
    signal.signal(signal.SIGTERM,end);signal.signal(signal.SIGINT,end)
    def guard():need(time.monotonic()-start<150 and free(w)>=3050000000 and free('/tmp')>=256*1024**2 and mem()>=2*1024**3 and usage(out)<=48*1024**2,'live resource guard')
    def run(name,cmd,cap):
        nonlocal pg
        guard();p=out/(name+'.log');deadline=min(start+150,time.monotonic()+cap)
        with p.open('xb')as f:
            q=subprocess.Popen([str(x)for x in cmd],cwd=out,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);pg=q.pid
            try:
                while q.poll()is None:
                    guard();need(time.monotonic()<deadline,'command deadline '+name)
                    try:q.wait(timeout=1)
                    except subprocess.TimeoutExpired:pass
                rc=q.returncode
            except BaseException:kill(signal.SIGKILL);q.wait();raise
            finally:kill(signal.SIGKILL);pg=None
        print(name,rc,sha(p),flush=True);need(rc==0,name+' failed');return p.read_text()
    meta={'lease':z.lease,'pid':os.getpid(),'host':socket.gethostname(),'cpu':cpus[0],'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'workspace_free':free(w),'memory_available':mem(),'old':OLD,'max':MAX,'max_binary_sha':MAX_BINARY,'parts':PARTS,'max_reference_sha':REFERENCE_SHA,'old_archived_per_fen_available':False,'runner_sha':sha(P(__file__)),'scope':'source exact local classical only; N5 Linux build not historical Windows PGO binary'}
    (out/'START.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n');print('ACTUAL_DIAGNOSTIC_START',json.dumps(meta),flush=True)
    # Verify current exact original binary first; no attempt if it differs from archived current-source vector.
    current=parse(run('MAX-exact-E103-bench5',[exe,'bench','5'],15));need(current['lines']==REFERENCE and current['signature_sha256']==REFERENCE_SHA and current['nodes']==34256,'MAX archived eight-FEN signature mismatch')
    src=out/'old';src.mkdir(mode=0o700)
    for f,data in inputs.items():
        p=src/f;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    oldexe=out/'n5-classical-local'
    compiler=run('compiler',['g++','--version'],5)
    cmd=['g++','-std=c++20','-O3','-DNDEBUG','-mavx2','-mbmi2','-pthread','-I'+str(src/'src'),*[src/'src'/(x+'.cpp')for x in CORE],'-o',oldexe]
    run('N5-source-exact-build',cmd,90)
    for f,data in inputs.items():need((src/f).read_bytes()==data,'old source mutation')
    old=parse(run('N5-local-bench5',[oldexe,'bench','5'],15));need(old['nodes']==34018,'old N5 historical aggregate mismatch; no rebaseline')
    report={'status':'DIAGNOSTIC_PROVENANCE_PASS_ONLY','old_local_binary_sha':sha(oldexe),'old_archived_binary_not_reproduced':True,'old_archived_eight_rows_unavailable':True,'new_old_rows':old,'max_current_rows':current,'max_matches_historical_all_eight':True,'compiler':compiler.splitlines()[0],'command':[str(x)for x in cmd],'original_e103_gate':'FAIL_UNCHANGED','candidate_built':False,'games':0,'elo':None,'elapsed_s':time.monotonic()-start,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    (out/'TERMINAL.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('ACTUAL_DIAGNOSTIC_TERMINAL',json.dumps(report,sort_keys=True),flush=True)
if __name__=='__main__':main()
