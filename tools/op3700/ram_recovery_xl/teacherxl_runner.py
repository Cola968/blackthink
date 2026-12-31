"""EVAL_ONLY isolated runner. Exact engine plan/lease and external membership gates are mandatory."""
import hashlib, json, os, pathlib, re, selectors, signal, subprocess, time, fcntl, shutil
import chess
import teacherxl_checkpoint_contract as c

POLICY='TOP3_SINGLE_NATIVE_5K_FIRST2_WITHIN50CP_AUTO_ONLY'
NATIVE=re.compile(r'^info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)$')
def need(ok,msg): c.need(ok,msg)
def append(fd, obj):
    fd.write(c.canon(obj));fd.flush();os.fsync(fd.fileno())
def proc_identity(pid):
    # /proc stat comm may contain spaces; use last ')' delimiter.
    s=pathlib.Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()
    return dict(pid=pid,pgid=int(s[2]),start_ticks=int(s[19]),boot_id=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip())
def group_absent(pgid):
    try: os.killpg(pgid,0)
    except ProcessLookupError:return True
    except PermissionError:return False
    return False
def parse_info(line):
    if not line.startswith('info ') or ' pv ' not in line:return None
    a,p=line.split(' pv ',1); t=a.split()
    if 'depth' not in t or 'score' not in t or 'nodes' not in t:return None
    k=t.index('score')
    if t[k+1] not in ('cp','mate'):return None
    return dict(depth=int(t[t.index('depth')+1]),completed='seldepth' in t,
                mpv=int(t[t.index('multipv')+1]) if 'multipv' in t else 1,
                score_type=t[k+1],score=int(t[k+2]),nodes=int(t[t.index('nodes')+1]),
                bound='lower' if 'lowerbound' in t else ('upper' if 'upperbound' in t else 'exact'),pv=p.split())
def record_pv(board, info, fd):
    # Persist every actually observed legal PV (even unfinished iterations).
    b=board.copy(stack=True);keys=[c.orbit(b).hex()]
    for m in info['pv']:
        need(b.outcome(claim_draw=False) is None,'PV after terminal')
        b.push(b.parse_uci(m));keys.append(c.orbit(b).hex())
    append(fd,dict(kind='observed_pv',uci=info['pv'],orbits=keys))
class Engine:
    def __init__(self, exe, net, lane, hash_mb, deadline, max_bytes, require_mpv, hidden=768):
        self.lane=pathlib.Path(lane);self.lane.mkdir(exist_ok=False);c.fsync_dir(self.lane.parent)
        self.deadline=deadline;self.max_bytes=max_bytes;self.hidden=hidden;self.require_mpv=require_mpv
        self.raw=(self.lane/'uci.jsonl').open('xb');self.paths=(self.lane/'observed-paths.jsonl').open('xb')
        self.p=None;self.buf=b'';self.sel=None;self.closed=False
        c.immutable(self.lane/'SPAWN-INTENT.json',dict(exe=str(exe),net=str(net),engine_sha=c.sha(exe),net_sha=c.sha(net),boot_id=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(),controller=proc_identity(os.getpid())))
        try:
            self.err=(self.lane/'stderr.log').open('xb')
            self.p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.err,start_new_session=True,bufsize=0)
            identity=proc_identity(self.p.pid);need(identity['pgid']==self.p.pid,'process group isolation')
            c.immutable(self.lane/'SPAWN-IDENTITY.json',identity)
            self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
            self.send('uci');opts=self.until('uciok',20);self.multipv=any(x.startswith('option name MultiPV ') for x in opts)
            need(not require_mpv or self.multipv,'pinned UCI does not advertise MultiPV')
            for k,v in [('Threads',1),('Hash',hash_mb),('EvalMode','nnue'),('OwnBook','false'),('Ponder','false'),('EvalFile',net)]:
                self.send(f'setoption name {k} value {v}')
            self.send('isready');response=self.until('readyok',30)
            need(f'info string EvalFile loaded: hidden {hidden}' in response,'explicit net load missing')
            self.send('ucinewgame');self.send('isready');self.until('readyok',30)
        except BaseException:
            self.abort();raise
    def guard(self):
        need(time.monotonic()<self.deadline,'root deadline')
        need(shutil.disk_usage(self.lane).free>=c.HARD_RESERVE+64*1024**2,'space guard')
        need(self.raw.tell()+self.paths.tell()+self.err.tell()<=self.max_bytes,'per-lane output cap')
    def send(self,s):
        self.guard();append(self.raw,dict(direction='in',line=s));self.p.stdin.write((s+'\n').encode()); self.p.stdin.flush()
    def line(self,deadline):
        while b'\n' not in self.buf:
            self.guard();remain=min(deadline,self.deadline)-time.monotonic();need(remain>0,'engine response timeout')
            need(self.sel.select(min(remain,1.0)) or time.monotonic()<min(deadline,self.deadline),'engine timeout')
            if not self.sel.select(0):continue
            chunk=os.read(self.p.stdout.fileno(),65536);need(chunk,'engine EOF');self.buf+=chunk
            need(len(self.buf)<=1024*1024,'UCI oversized output')
        h,self.buf=self.buf.split(b'\n',1);s=h.decode('utf-8',errors='strict').strip();append(self.raw,dict(direction='out',line=s))
        need(not any(w in s.lower() for w in ('rejected','invalid fen','illegal move ignored','allocation failed','using classical')),'engine diagnostic failure')
        return s
    def until(self,token,seconds):
        d=time.monotonic()+seconds;lines=[]
        while True:
            l=self.line(d);lines.append(l)
            if l==token or l.startswith(token+' '):return lines
            need(len(lines)<100000,'too many UCI lines')
    def query(self, board, position, budget, multipv=1):
        need(multipv==1 or self.multipv,'no MultiPV support')
        if self.multipv:self.send(f'setoption name MultiPV value {multipv}')
        self.send(position);self.send('isready');self.until('readyok',10)
        append(self.paths,dict(kind='query_root',orbit=c.orbit(board).hex(),budget=budget))
        self.send(f'go nodes {budget}'); lines=self.until('bestmove',120)
        matches=[NATIVE.fullmatch(x) for x in lines if x.startswith('info string ram72')]
        need(len(matches)==1 and matches[0],'single native node/score receipt required')
        n,s,d,completed,played,h=matches[0].groups();native=dict(nodes=int(n),score=int(s),depth=int(d),completed=completed,played=played,hidden=int(h))
        best=lines[-1].split()[1];need(native['hidden']==self.hidden and best==played and board.parse_uci(best) in board.legal_moves,'native identity / illegal bestmove')
        infos=[]
        for x in lines:
            i=parse_info(x)
            if i is not None:record_pv(board,i,self.paths);infos.append(i)
        need(0<native['nodes']<=budget+1,'native budget exceeded')
        comp=[i for i in infos if i['completed'] and i['depth']==native['depth'] and i['mpv']==1 and i['bound']=='exact']
        need(comp and comp[-1]['pv'][0]==completed and comp[-1]['nodes']<=native['nodes'],'completed score attribution missing')
        top=comp[-1];need(top['score_type']=='mate' or top['score']==native['score'],'native CP mismatch')
        need(top['score_type']=='cp' or abs(native['score'])>29000,'mate mismatch')
        # Abort PV may differ from last proven CP; preserve both rather than attach CP to played move.
        result=dict(nodes=native['nodes'],cp=top['score'] if top['score_type']=='cp' else None,
                    mate=top['score'] if top['score_type']=='mate' else None,bestmove=best,
                    completed_move=completed,depth=native['depth'],bound='exact',native=native)
        if multipv>1:
            same={i['mpv']:i for i in infos if i['completed'] and i['depth']==native['depth'] and i['bound']=='exact'}
            count=min(multipv,board.legal_moves.count())
            need(set(same)==set(range(1,count+1)),'incomplete single-query MultiPV')
            chosen=[same[i] for i in range(1,count+1)]
            need(all(i['score_type']=='cp' and i['nodes']<=native['nodes'] for i in chosen),'non-CP or misattributed candidate')
            candidates=[dict(uci=i['pv'][0],score=i['score']) for i in chosen]
            need(best==completed==candidates[0]['uci'] and len({i['uci'] for i in candidates})==count and [i['score'] for i in candidates]==sorted([i['score'] for i in candidates],reverse=True),'candidate order/native best mismatch')
            result['candidates']=candidates
        return result
    def close(self):
        self.send('quit');rc=self.p.wait(timeout=10);need(rc==0 and group_absent(self.p.pid),'engine exit/group unverified')
        self._close_files();c.immutable(self.lane/'EXIT.json',dict(exit=rc,group_empty=True,uci_sha=c.sha(self.lane/'uci.jsonl'),paths_sha=c.sha(self.lane/'observed-paths.jsonl'),stderr_sha=c.sha(self.lane/'stderr.log')))
    def _close_files(self):
        if self.closed:return
        self.closed=True
        if self.sel:self.sel.close()
        if self.p:
            self.p.stdin.close();self.p.stdout.close()
        for f in (self.raw,self.paths,getattr(self,'err',None)):
            if f:f.close()
    def abort(self):
        if self.closed:return
        if self.p:
            try:os.killpg(self.p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:self.p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(self.p.pid,signal.SIGKILL);self.p.wait(timeout=3)
        self._close_files()
        c.immutable(self.lane/'ABORT-HOLD.json',dict(status='HOLD_ALL_RESERVED_AND_OBSERVED',exit=self.p.returncode if self.p else None,group_empty=group_absent(self.p.pid) if self.p else None))

def run_root(directory, plan, r, *, exe, net, grant_path, grant_sha, forbidden_gids, known, prior, hash_mb=64, seconds=1800, max_root_bytes=24*1024**2):
    """No CLI launch path intentionally: root must supply its independently verified exact inventory readers.
    Grant binds stable command policy + actual plan, engine/net and resource limits."""
    d=pathlib.Path(directory);exe=pathlib.Path(exe).resolve();net=pathlib.Path(net).resolve()
    need(c.sha(grant_path)==grant_sha,'grant checksum');g=c.jread(grant_path)
    need(g==dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=POLICY,plan_sha=c.digest(plan),engine_sha=c.sha(exe),net_sha=c.sha(net),root_index=r['index'],hash_mb=hash_mb,max_seconds=seconds,max_root_bytes=max_root_bytes),'grant mismatch')
    need(c.sha(exe)==plan['engine_sha'] and c.sha(net)==plan['net_sha'],'engine/net pin mismatch')
    reservations=c.check_plan(plan,forbidden_gids,known,prior)
    need(r==plan['roots'][r['index']],'root not frozen')
    need(c.storage_gate(shutil.disk_usage(d).free,1,max_root_bytes),'storage reservation insufficient')
    # Separate immutable lineage only; refuse any preexisting lane/root (no silent retry).
    lock=(d/'runner.lock').open('ab')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        a=d/f"root-{r['index']:05d}";need(not a.exists(),'existing root: no automatic retry')
        for old in d.glob('root-*'):
            need((old/'COMPLETE.json').is_file(),'old incomplete root; hold all reserved and observed')
            lanes=[x for x in old.iterdir() if x.is_dir()]
            need(len(lanes)==19,'incomplete old lane inventory')
            for x in lanes:
                i=c.jread(x/'SPAWN-IDENTITY.json');ex=c.jread(x/'EXIT.json')
                need(i['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip() and group_absent(i['pgid']),'old executor/process-group absence not independently proven')
                need(ex['exit']==0 and ex['group_empty'] is True and all(c.sha(x/name)==ex[key] for name,key in [('uci.jsonl','uci_sha'),('observed-paths.jsonl','paths_sha'),('stderr.log','stderr_sha')]),'old lane receipt mismatch')
            ix=int(old.name.split('-')[1]);need(c.classify(d,plan)[ix]==(ix,'COMPLETE_REPLAY_VERIFIED'),'older root replay unverified')
        if not (d/'RESERVATIONS.json').exists():c.immutable(d/'RESERVATIONS.json',dict(plan_sha=c.digest(plan),**reservations))
        else:need(c.jread(d/'RESERVATIONS.json')==dict(plan_sha=c.digest(plan),**reservations),'reservation mismatch')
        a.mkdir();c.fsync_dir(d);c.immutable(a/'START.json',dict(status=c.STATUS,plan_sha=c.digest(plan),root_sha=c.digest(r)))
        deadline=time.monotonic()+seconds; labels=[];games=[];base,_=c.replay_prefix(r['prefix'])
        def engine(lane, mpv):
            used=sum(p.stat().st_size for p in a.rglob('*') if p.is_file())
            need(used<max_root_bytes,'root byte cap');return Engine(exe,net,a/lane,hash_mb,deadline,max_root_bytes-used,mpv)
        for budget in c.BUDGETS:
            e=engine(f'cold-{budget}',True)
            try:
                q=e.query(chess.Board(r['fen']),f"position fen {r['fen']}",budget);e.close()
            except BaseException:e.abort();raise
            l=dict(q,budget=budget,feature_orbit=r['feature_orbit'],cold=True,history=False,threads=1,engine_exit_verified=True)
            need(q['cp'] is not None and q['nodes'] in (budget,budget+1),'cold fixed-node CP gate')
            if budget==10000:need(abs(q['cp'])<=600,'cold root CP exclusion')
            c.immutable(a/f'cold-{budget}.json',l);labels.append(l)
        c.immutable(a/'labels.json',labels)
        for i in range(c.GAMES):
            e=engine(f'lane-{i:02d}',True);b=base.copy(stack=True);moves=[];hist=list(r['prefix'])
            try:
                while b.outcome(claim_draw=False) is None:
                    j=len(moves);q=e.query(b,'position startpos moves '+' '.join(hist),c.GAME_BUDGET,3 if j<2 else 1)
                    u=q['bestmove'];cs=q.get('candidates',[])
                    if j<2:
                        eligible=[x['uci'] for x in cs if x['score']>=cs[0]['score']-50]
                        h=hashlib.sha256(f"teacherxl:{r['random_seeds'][i]}:{j}".encode()).digest()
                        u=eligible[int.from_bytes(h[:8],'little')%len(eligible)]
                    move=dict(q,uci=u,variant_random=j<2,candidates=cs)
                    if q['nodes']<c.GAME_BUDGET:
                        need(b.legal_moves.count()==1 or q['mate'] not in (None,0),'unexplained early stop')
                        move['early_stop']='SINGLE_LEGAL' if b.legal_moves.count()==1 else 'PROVEN_MATE'
                    b.push(b.parse_uci(u));hist.append(u);moves.append(move);append(e.paths,dict(kind='played',uci=u,orbit=c.orbit(b).hex()))
                o=b.outcome(claim_draw=False);e.close()
            except BaseException:e.abort();raise
            game=dict(gid=r['game_gids'][i],seed=r['random_seeds'][i],budget=c.GAME_BUDGET,engine_exit_verified=True,prefix=r['prefix'],variation_method='SEEDED_OWN_ENGINE_FIRST_TWO_PLIES_ONLY',optional_claims='not_claimed',moves=moves,result=o.result(),termination=o.termination.name)
            c.validate_game(r,game,i);c.immutable(a/f'game-{i:02d}.json',game);games.append(game)
        receipt=c.validate_complete(r,labels,games)
        # Exact additional search paths preserved separately; never pretend only played paths are held.
        delta=set(receipt['observed_orbits'])
        for path in a.glob('*/observed-paths.jsonl'):
            for line in path.read_bytes().splitlines():
                x=json.loads(line);delta.update(x.get('orbits',[]))
                if 'orbit' in x:delta.add(x['orbit'])
        c.immutable(a/'ALL-OBSERVED-ORBIT-HOLDS.json',dict(orbits=sorted(delta),root_sha=c.digest(r)))
        c.immutable(a/'COMPLETE.json',receipt)
        need(c.classify(d,plan)[r['index']]==(r['index'],'COMPLETE_REPLAY_VERIFIED'),'independent replay failure')
        return receipt
    finally:
        lock.close()
