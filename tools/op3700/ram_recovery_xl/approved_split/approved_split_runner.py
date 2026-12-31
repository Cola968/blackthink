"""Approved split integration. Root must supply externally verified plan/inventory and grant.
No standalone native CLI: no actual native run before external admission + lease.
"""
import pathlib, json, os, fcntl, shutil, time
import chess
import teacherxl_checkpoint_contract as c
import bounded_split_policy as p
from teacherxl_runner import need,group_absent,append,NATIVE,parse_info,proc_identity

def namespace(pid):
    return os.readlink(f'/proc/{pid}/ns/pid')

class NamespacedSplitEngine(p.SplitEngine):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        try:
            controller=proc_identity(os.getpid());child=proc_identity(self.p.pid)
            ns=namespace(os.getpid())
            need(namespace(self.p.pid)==ns and child==c.jread(self.lane/'SPAWN-IDENTITY.json'),'namespace/identity mismatch')
            need(controller==c.jread(self.lane/'SPAWN-INTENT.json')['controller'],'controller identity mismatch')
            c.immutable(self.lane/'PID-NAMESPACE.json',dict(namespace=ns,controller=controller,child=child))
        except BaseException:
            self.abort();raise

def lane_namespace(d):
    i=c.jread(d/'SPAWN-IDENTITY.json');intent=c.jread(d/'SPAWN-INTENT.json');ns=c.jread(d/'PID-NAMESPACE.json')
    need(ns['child']==i and ns['controller']==intent['controller'] and ns['namespace']==namespace(os.getpid()),'namespace receipt mismatch')
    need(i['boot_id']==intent['boot_id']==ns['controller']['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'boot identity mismatch')
    return ns

def auth_grant_for(plan,ix,g):
    return dict(g,root_index=ix)

def verify_root(directory,plan,ix,selection,selection_sha,grant,expected=None):
    """Independent disk reader with exact transcript correspondence and all path holds.
    Read only; never marks a partial run complete or grants a launch.
    """
    r=plan['roots'][ix];a=pathlib.Path(directory)/f'root-{ix:05d}'
    auth=dict(plan=plan,grant=grant,selection=selection,verified_selection_sha=selection_sha)
    p.check_selected(**auth);need(grant['root_index']==ix,'grant root mismatch')
    need(c.jread(a/'START.json')==dict(status=c.STATUS,plan_sha=c.digest(plan),root_sha=c.digest(r)),'start mismatch')
    labels=c.jread(a/'labels.json');games=[c.jread(a/f'game-{i:02d}.json') for i in range(c.GAMES)]
    rec=p.validate_complete(r,labels,games,**auth)
    need(rec==(c.jread(a/'COMPLETE.json') if expected is None else expected),'complete receipt mismatch')
    need(not (a/'REJECTED-ROOT.json').exists(),'rejected root')
    delta=set(rec['observed_orbits']);lanes={x.name for x in a.iterdir() if x.is_dir()}
    expected_lanes={f'cold-{n}' for n in c.BUDGETS}|{f'lane-{i:02d}' for i in range(c.GAMES)}
    need(lanes==expected_lanes,'unexpected lane set')
    def lane(name,requests):
        d=a/name; ex=c.jread(d/'EXIT.json')
        need(ex['exit']==0 and ex['group_empty'] is True and not (d/'ABORT-HOLD.json').exists(),'missing clean lane exit')
        need(all(c.sha(d/n)==ex[k] for n,k in [('uci.jsonl','uci_sha'),('observed-paths.jsonl','paths_sha'),('stderr.log','stderr_sha')]),'lane hash mismatch')
        lane_namespace(d)
        identity=c.jread(d/'SPAWN-IDENTITY.json');intent=c.jread(d/'SPAWN-INTENT.json')
        need(intent['engine_sha']==plan['engine_sha'] and intent['net_sha']==plan['net_sha'] and identity['pgid']==identity['pid'] and identity['boot_id']==intent['boot_id'],'lane identity mismatch')
        raw=[json.loads(x) for x in (d/'uci.jsonl').read_bytes().splitlines()]
        need(sum(z['direction']=='in' and z['line']==f"setoption name EvalFile value {intent['net']}" for z in raw)==1,'missing exact EvalFile option')
        need(sum(z['direction']=='out' and z['line']=='info string EvalFile loaded: hidden 768' for z in raw)==1,'missing explicit NNUE acknowledgement')
        chunks=[];active=None;position=None;reset=False
        for line in raw:
            s=line['line'];direction=line['direction']
            if direction=='in':
                if s=='ucinewgame':reset=True
                if s.startswith('position '):position=s
                if s.startswith('go nodes '):
                    need(active is None and position is not None,'duplicate/native request without position')
                    active=[s,position,reset,[]];reset=False
            elif active is not None:
                active[3].append(s)
                if s.startswith('bestmove '):chunks.append(active);active=None
        need(active is None and len(chunks)==len(requests),'native request count mismatch')
        expected_paths=[]
        previous_restricted=False
        for (cmd,pos,reset,lines),(board,go,want_pos,q,restricted,played) in zip(chunks,requests):
            need(cmd==go and pos==want_pos and (not (restricted or previous_restricted) or reset),'raw command/history/reset mismatch')
            previous_restricted=restricted
            matches=[NATIVE.fullmatch(x) for x in lines if x.startswith('info string ram72')]
            need(len(matches)==1 and matches[0],'native receipt count')
            n,s,d,completed,best,h=matches[0].groups()
            need((int(n),int(s),int(d),completed,best,int(h))==(q['nodes'],q['native_score'] if restricted else q['native']['score'],q['depth'],q['completed_move'],q['bestmove'],768),'raw native receipt mismatch')
            need(lines[-1].split()[1]==best,'raw bestmove mismatch')
            infos=[z for x in lines if (z:=parse_info(x)) is not None]
            comp=[z for z in infos if z['completed'] and z['depth']==int(d) and z['mpv']==1 and z['bound']=='exact']
            need(comp and comp[-1]['pv'][0]==completed and comp[-1]['nodes']<=int(n),'raw completed exact PV')
            top=comp[-1];need((q['cp'],q['mate'])==((top['score'],None) if top['score_type']=='cp' else (None,top['score'])),'raw score mismatch')
            req=dict(kind='restricted_query_root' if restricted else 'query_root',orbit=c.orbit(board).hex(),budget=q['budget'] if restricted else int(go.split()[2]))
            if restricted:req['allowed']=q['allowed']
            expected_paths.append(req)
            for info in infos:
                need(not restricted or info['pv'][0] in q['allowed'],'raw restricted PV escapes searchmoves')
                bb=board.copy(stack=True);keys=[c.orbit(bb).hex()]
                for u in info['pv']:
                    need(bb.outcome(claim_draw=False) is None,'PV after terminal')
                    bb.push(bb.parse_uci(u));keys.append(c.orbit(bb).hex())
                expected_paths.append(dict(kind='observed_pv',uci=info['pv'],orbits=keys))
            if played:
                bb=board.copy(stack=True);bb.push_uci(played)
                expected_paths.append(dict(kind='played',uci=played,orbit=c.orbit(bb).hex()))
        actual=[json.loads(x) for x in (a/name/'observed-paths.jsonl').read_bytes().splitlines()]
        need(actual==expected_paths,'raw/observed path ledger mismatch')
        for x in actual:
            delta.update(x.get('orbits',[]))
            if 'orbit' in x:delta.add(x['orbit'])
    for n,l in zip(c.BUDGETS,labels):
        need(c.jread(a/f'cold-{n}.json')==l,'per-budget cold receipt mismatch')
        lane(f'cold-{n}',[(chess.Board(r['fen']),f'go nodes {n}',f"position fen {r['fen']}",l,False,None)])
    for i,g in enumerate(games):
        b,_=c.replay_prefix(r['prefix']);hist=list(r['prefix']);requests=[]
        for j,m in enumerate(g['moves']):
            pos='position startpos moves '+' '.join(hist)
            if j<2:
                for k,q in enumerate(m['queries']):
                    go=f"go nodes {q['budget']} searchmoves "+' '.join(q['allowed'])
                    requests.append((b.copy(stack=True),go,pos,q,True,m['uci'] if k==len(m['queries'])-1 else None))
            else:requests.append((b.copy(stack=True),'go nodes 5000',pos,m,False,m['uci']))
            b.push_uci(m['uci']);hist.append(m['uci'])
        lane(f'lane-{i:02d}',requests)
    need(c.jread(a/'ALL-OBSERVED-ORBIT-HOLDS.json')==dict(orbits=sorted(delta),root_sha=c.digest(r)),'observed orbit union mismatch')
    return rec

def run_root(directory, plan, r, *, exe, net, grant_path, grant_sha, forbidden_gids, known, prior, selection_path, selection_sha, hash_mb=64, seconds=1800, max_root_bytes=24*1024**2):
    """No CLI launch path intentionally: root must supply its independently verified exact inventory readers.
    Grant binds stable command policy + actual plan, engine/net and resource limits."""
    d=pathlib.Path(directory);exe=pathlib.Path(exe).resolve();net=pathlib.Path(net).resolve()
    need(c.sha(grant_path)==grant_sha,'grant checksum');g=c.jread(grant_path)
    need(g==dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=p.POLICY,node_cap_semantics=p.CAP_SEMANTICS,policy_selection_sha=selection_sha,plan_sha=c.digest(plan),engine_sha=c.sha(exe),net_sha=c.sha(net),root_index=r['index'],hash_mb=hash_mb,max_seconds=seconds,max_root_bytes=max_root_bytes),'grant mismatch')
    need(c.sha(exe)==plan['engine_sha'] and c.sha(net)==plan['net_sha'],'engine/net pin mismatch')
    need(c.sha(selection_path)==selection_sha,'selection file checksum')
    sel=c.jread(selection_path)
    auth=dict(plan=plan,grant=g,selection=sel,verified_selection_sha=selection_sha)
    p.check_selected(**auth)
    reservations=c.check_plan(plan,forbidden_gids,known,prior)
    need(all(0xF1000000<=x<=0xF1FFFFFF for x in reservations['reserved_gids']),'unreserved GID namespace')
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
                lane_namespace(x)
                i=c.jread(x/'SPAWN-IDENTITY.json');ex=c.jread(x/'EXIT.json')
                need(i['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip() and group_absent(i['pgid']),'old executor/process-group absence not independently proven')
                need(ex['exit']==0 and ex['group_empty'] is True and all(c.sha(x/name)==ex[key] for name,key in [('uci.jsonl','uci_sha'),('observed-paths.jsonl','paths_sha'),('stderr.log','stderr_sha')]),'old lane receipt mismatch')
            ix=int(old.name.split('-')[1]);verify_root(d,plan,ix,sel,selection_sha,auth_grant_for(plan,ix,g))
        if not (d/'RESERVATIONS.json').exists():c.immutable(d/'RESERVATIONS.json',dict(plan_sha=c.digest(plan),**reservations))
        else:need(c.jread(d/'RESERVATIONS.json')==dict(plan_sha=c.digest(plan),**reservations),'reservation mismatch')
        a.mkdir();c.fsync_dir(d);c.immutable(a/'START.json',dict(status=c.STATUS,plan_sha=c.digest(plan),root_sha=c.digest(r)))
        deadline=time.monotonic()+seconds; labels=[];games=[];base,_=c.replay_prefix(r['prefix'])
        def engine(lane, mpv):
            used=sum(p.stat().st_size for p in a.rglob('*') if p.is_file())
            need(used<max_root_bytes,'root byte cap');return NamespacedSplitEngine(exe,net,a/lane,hash_mb,deadline,max_root_bytes-used,False)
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
                    j=len(moves);position='position startpos moves '+' '.join(hist)
                    if j<2:
                        try:move=p.split_ply(e,b,position,r['random_seeds'][i],j,**auth)
                        except BaseException as ex:
                            c.immutable(a/'REJECTED-ROOT.json',dict(status='HOLD_ALL_RESERVED_AND_OBSERVED',lane=i,ply=j,reason=str(ex)))
                            raise
                        u=move['uci']
                        if j==1:
                            e.send('ucinewgame');e.send('isready');e.until('readyok',30)
                    else:
                        q=e.query(b,position,c.GAME_BUDGET)
                        u=q['bestmove'];move=dict(q,uci=u,policy='BESTMOVE_SINGLE_NATIVE_5K')
                        if q['nodes']<c.GAME_BUDGET:
                            need(b.legal_moves.count()==1 or q['mate'] not in (None,0),'unexplained early stop')
                            move['early_stop']='SINGLE_LEGAL' if b.legal_moves.count()==1 else 'PROVEN_MATE'
                    b.push(b.parse_uci(u));hist.append(u);moves.append(move);append(e.paths,dict(kind='played',uci=u,orbit=c.orbit(b).hex()))
                o=b.outcome(claim_draw=False);e.close()
            except BaseException:e.abort();raise
            game=dict(gid=r['game_gids'][i],seed=r['random_seeds'][i],budget=c.GAME_BUDGET,engine_exit_verified=True,prefix=r['prefix'],variation_policy=p.POLICY,optional_claims='not_claimed',moves=moves,result=o.result(),termination=o.termination.name)
            p.validate_game(r,game,i);c.immutable(a/f'game-{i:02d}.json',game);games.append(game)
        receipt=p.validate_complete(r,labels,games,**auth)
        # Exact additional search paths preserved separately; never pretend only played paths are held.
        delta=set(receipt['observed_orbits'])
        for path in a.glob('*/observed-paths.jsonl'):
            for line in path.read_bytes().splitlines():
                x=json.loads(line);delta.update(x.get('orbits',[]))
                if 'orbit' in x:delta.add(x['orbit'])
        c.immutable(a/'ALL-OBSERVED-ORBIT-HOLDS.json',dict(orbits=sorted(delta),root_sha=c.digest(r)))
        verify_root(d,plan,r['index'],sel,selection_sha,g,expected=receipt)
        c.immutable(a/'COMPLETE.json',receipt)
        verify_root(d,plan,r['index'],sel,selection_sha,g)
        return receipt
    finally:
        lock.close()
