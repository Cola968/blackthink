"""EVAL-only unique-prefix beam. Requires separately verified Opus #8252288305 grant.
Old plan 16 IDs retained as holds; only first <=4 actually used. No CLI.
"""
import collections,hashlib, pathlib, os, shutil, fcntl, time, re
import chess
import teacherxl_checkpoint_contract as c
import bounded_split_policy as p
from approved_split_runner import NamespacedSplitEngine,lane_namespace
from teacherxl_runner import need,group_absent,append
from raw_lane_v2 import verify_lane

POLICY='SPLIT_SINGLEPV_BEAM4_DEPTH4_UNIQUE_NEAR50_AUTO_ONLY_V2'
CAP_SEMANTICS=p.CAP_SEMANTICS
BEAM=4
DEPTH=4

def check_selected(plan, grant, selection, verified_selection_sha):
    need(plan.get('variation_policy')==POLICY and plan.get('variation_policy_version')==2 and plan.get('node_cap_semantics')==CAP_SEMANTICS, 'V2 plan mismatch')
    need(c.digest(selection)==verified_selection_sha==plan['policy_selection_sha']==grant['policy_selection_sha'],'selection pin')
    need(selection.get('decision')=='APPROVED' and selection.get('authority')=='OPUS' and selection.get('policy')==POLICY and selection.get('node_cap_semantics')==CAP_SEMANTICS and selection.get('source_ref')=='https://github.com/Cola968/blackthink/issues/57#issuecomment-8252288305' and re.fullmatch('[a-f0-9]{64}',selection['source_body_sha']),'V2 explicit policy receipt')
    need(grant['plan_sha']==c.digest(plan) and grant['policy']==POLICY and grant['status']=='ROOT_AUTHORIZED_EVAL_ONLY','grant mismatch')

def history_board(base,prefix):
    b=base.copy(stack=True)
    for u in prefix:
        need(b.outcome(claim_draw=False) is None,'prefix after terminal')
        b.push(b.parse_uci(u))
    return b

def stratify(b):
    def passer(s,color):
        f=chess.square_file(s);r=chess.square_rank(s)
        return not any(abs(chess.square_file(o)-f)<=1 and (chess.square_rank(o)>r if color else chess.square_rank(o)<r) for o in b.pieces(chess.PAWN,not color))
    n=len(b.piece_map())
    return dict(men='32-24' if n>=24 else '23-14' if n>=14 else '<=13',stm='white' if b.turn else 'black',passed_pawn=any(passer(s,col) for col in (chess.WHITE,chess.BLACK) for s in b.pieces(chess.PAWN,col)),capture_or_check=any(b.is_capture(m) or b.gives_check(m) for m in b.legal_moves))

def beam(base,seed,query):
    """Call query(board,relative-prefix) -> restricted query receipts, once per live prefix.
    Fixed SHA rank independent of game outcomes. Terminal prefixes carried, not replaced.
    """
    frontier=[()];visited=[];holds={c.orbit(base).hex()}
    for depth in range(DEPTH):
        children=[]
        for prefix in frontier:
            b=history_board(base,prefix)
            if b.outcome(claim_draw=False) is not None:
                children.append(prefix);continue
            rec=query(b,prefix)
            x=p.choose(b,rec,seed,0) # existing unchanged candidate eligibility and cap; ignore sampled move
            eligible=tuple(x['eligible'])
            visited.append(dict(prefix=list(prefix),queries=rec,eligible=list(eligible),native_total=x['native_total']))
            for u in eligible:
                child=prefix+(u,);bb=history_board(base,child);holds.add(c.orbit(bb).hex());children.append(child)
        need(len(children)==len(set(children)) and children,'duplicate or empty prefix tree')
        def rank(k):return (hashlib.sha256(c.canon(['xl-v2-beam',seed,depth,list(k)])).digest(),k)
        frontier=sorted(children,key=rank)[:BEAM]
    need(1<=len(frontier)<=BEAM and len(set(frontier))==len(frontier),'bad selected leaves')
    return dict(seed=seed,depth=DEPTH,width=BEAM,queries=visited,prefixes=[list(k) for k in frontier],stratum=stratify(base),tree_orbits=sorted(holds),physical_tree_native_nodes=sum(x['native_total'] for x in visited))

def replay_tree(base,r,tree):
    queries=iter(tree['queries']);requests=[]
    def query(b,prefix):
        x=next(queries);need(x['prefix']==list(prefix),'tree transcript order mismatch')
        pos='position startpos moves '+' '.join(r['prefix']+list(prefix))
        for q in x['queries']:
            requests.append((b.copy(stack=True),f"go nodes {q['budget']} searchmoves "+' '.join(q['allowed']),pos,q,True,None))
        return x['queries']
    reconstructed=beam(base,r['random_seeds'][0],query)
    need(reconstructed==tree and next(queries,None) is None,'tree receipt mismatch')
    return requests

def verify_root(directory,plan,ix,selection,selection_sha,grant,expected=None, *, _precommit=False):
    a=pathlib.Path(directory)/f'root-{ix:05d}';r=plan['roots'][ix]
    check_selected(plan,grant,selection,selection_sha);need(grant['root_index']==ix,'grant root mismatch')
    need(c.jread(a/'START.json')==dict(status=c.STATUS,plan_sha=c.digest(plan),root_sha=c.digest(r)),'start mismatch')
    labels=c.jread(a/'labels.json');c.validate_labels(r,labels)
    base,base_keys=c.replay_prefix(r['prefix']);tree=c.jread(a/'TREE.json');tree_requests=replay_tree(base,r,tree)
    delta=set(base_keys)|set(tree['tree_orbits']);n=len(tree['prefixes'])
    expected_lanes={f'cold-{k}' for k in c.BUDGETS}|{'tree'}|{f'lane-{i:02d}' for i in range(n)}
    need({x.name for x in a.iterdir() if x.is_dir()}==expected_lanes,'unexpected lane set')
    need(len(list(a.glob('game-*.json')))==n and not(a/'REJECTED-ROOT.json').exists(),'game set or rejected root')
    for budget,l in zip(c.BUDGETS,labels):
        need(c.jread(a/f'cold-{budget}.json')==l,'cold receipt mismatch')
        verify_lane(a,f'cold-{budget}',[(chess.Board(r['fen']),f'go nodes {budget}',f"position fen {r['fen']}",l,False,None)],plan,delta)
    verify_lane(a,'tree',tree_requests,plan,delta)
    games=[];full_paths=set();wdl=collections.Counter()
    for i,prefix in enumerate(tree['prefixes']):
        g=c.jread(a/f'game-{i:02d}.json');games.append(g)
        need(g['gid']==r['game_gids'][i] and g['prefix']==r['prefix'] and g['selected_variation']==prefix and g['variation_policy']==POLICY and g['budget']==c.GAME_BUDGET and g['optional_claims']=='not_claimed' and g['engine_exit_verified'] is True,'game receipt identity')
        b=history_board(base,prefix);hist=list(r['prefix'])+prefix;requests=[]
        for m in g['moves']:
            need(b.outcome(claim_draw=False) is None and m['uci']==m['bestmove']==m['completed_move'],'illegal/unaligned continuation')
            need(type(m['nodes']) is int and 0<m['nodes']<=c.GAME_BUDGET+1,'continuation node bound')
            if m['nodes']<c.GAME_BUDGET:
                need((m.get('early_stop')=='SINGLE_LEGAL' and b.legal_moves.count()==1) or (m.get('early_stop')=='PROVEN_MATE' and type(m.get('mate')) is int and m['mate']!=0),'unexplained early stop')
            requests.append((b.copy(stack=True),'go nodes 5000','position startpos moves '+' '.join(hist),m,False,m['uci']))
            b.push(b.parse_uci(m['uci']));hist.append(m['uci']);delta.add(c.orbit(b).hex())
        o=b.outcome(claim_draw=False);need(o is not None and g['result']==o.result() and g['termination']==o.termination.name,'not genuine automatic-rule result')
        need(tuple(hist) not in full_paths,'duplicate full trajectory');full_paths.add(tuple(hist));wdl[g['result']]+=1
        verify_lane(a,f'lane-{i:02d}',requests,plan,delta)
    rec=dict(status=c.STATUS,variation_policy=POLICY,policy_selection_sha=selection_sha,source_gid=r['source_gid'],root=r['feature_orbit'],root_index=ix,labels_sha=c.digest(labels),tree_sha=c.digest(tree),game_sha=[c.digest(g) for g in games],result_white=dict(wdl),all_game_gids=r['game_gids'],used_game_gids=r['game_gids'][:n],game_count=n,unique_count=n,independent_root_clusters=1,root_weight=1,observed_orbits=sorted(delta),stratum=tree['stratum'],physical_tree_native_nodes=tree['physical_tree_native_nodes'])
    if expected is not None:need(rec==expected,'complete receipt mismatch')
    elif not _precommit:
        need((a/'COMPLETE.json').exists() and rec==c.jread(a/'COMPLETE.json'),'complete receipt mismatch')
        need(c.jread(a/'ALL-OBSERVED-ORBIT-HOLDS.json')==dict(orbits=rec['observed_orbits'],root_sha=c.digest(r)),'orbit hold receipt mismatch')
    return rec

def run_root(directory,plan,r,*,exe,net,grant_path,grant_sha,forbidden_gids,known,prior,selection_path,selection_sha,hash_mb=64,seconds=1800,max_root_bytes=24*1024**2):
    d=pathlib.Path(directory);exe=pathlib.Path(exe).resolve();net=pathlib.Path(net).resolve()
    need(c.sha(grant_path)==grant_sha and c.sha(selection_path)==selection_sha,'grant/selection checksum');g=c.jread(grant_path);sel=c.jread(selection_path)
    need(g==dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=POLICY,node_cap_semantics=CAP_SEMANTICS,policy_selection_sha=selection_sha,plan_sha=c.digest(plan),engine_sha=c.sha(exe),net_sha=c.sha(net),root_index=r['index'],hash_mb=hash_mb,max_seconds=seconds,max_root_bytes=max_root_bytes),'grant mismatch')
    need(c.sha(exe)==plan['engine_sha'] and c.sha(net)==plan['net_sha'],'engine/net pin mismatch')
    check_selected(plan,g,sel,selection_sha);reservations=c.check_plan(plan,forbidden_gids,known,prior);need(all(0xF1000000<=v<=0xF1FFFFFF for v in reservations['reserved_gids']),'unreserved GID namespace')
    need(r==plan['roots'][r['index']] and c.storage_gate(shutil.disk_usage(d).free,1,max_root_bytes),'unfrozen root or storage guard')
    lock=(d/'runner.lock').open('ab')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);a=d/f"root-{r['index']:05d}";need(not a.exists(),'existing root: no automatic retry')
        # One root per lineage by design; fresh plan/grant/inventories for next root.
        need(not list(d.glob('root-*')),'only one root per V2 lineage')
        c.immutable(d/'RESERVATIONS.json',dict(plan_sha=c.digest(plan),**reservations));a.mkdir();c.fsync_dir(d);c.immutable(a/'START.json',dict(status=c.STATUS,plan_sha=c.digest(plan),root_sha=c.digest(r)))
        deadline=time.monotonic()+seconds;base,_=c.replay_prefix(r['prefix']);labels=[]
        def engine(name):
            used=sum(f.stat().st_size for f in a.rglob('*') if f.is_file());need(used<max_root_bytes,'root byte cap');return NamespacedSplitEngine(exe,net,a/name,hash_mb,deadline,max_root_bytes-used,False)
        for budget in c.BUDGETS:
            e=engine(f'cold-{budget}')
            try:q=e.query(chess.Board(r['fen']),f"position fen {r['fen']}",budget);e.close()
            except BaseException:e.abort();raise
            l=dict(q,budget=budget,feature_orbit=r['feature_orbit'],cold=True,history=False,threads=1,engine_exit_verified=True)
            need(q['cp'] is not None and q['nodes'] in (budget,budget+1),'cold fixed-node CP gate')
            if budget==10000:need(abs(q['cp'])<=600,'cold root CP exclusion')
            c.immutable(a/f'cold-{budget}.json',l);labels.append(l)
        c.immutable(a/'labels.json',labels)
        e=engine('tree')
        try:
            def query(b,prefix):
                legal=sorted(m.uci() for m in b.legal_moves);n,budget=p.requested_budget(len(legal));qs=[]
                pos='position startpos moves '+' '.join(r['prefix']+list(prefix))
                for i in range(n):
                    q=e.query_restricted(b,pos,budget,legal.copy());p.validate_receipt(b,legal,q,budget);qs.append(q);legal.remove(q['bestmove'])
                    need(sum(x['nodes'] for x in qs)+(n-i-1)*(budget+1)<=p.MAX_TOTAL,'aggregate native cap')
                return qs
            tree=beam(base,r['random_seeds'][0],query);e.close()
        except BaseException:e.abort();raise
        c.immutable(a/'TREE.json',tree) # freeze ALL selected prefixes before actual continuation.
        for i,prefix in enumerate(tree['prefixes']):
            e=engine(f'lane-{i:02d}');b=history_board(base,prefix);hist=list(r['prefix'])+prefix;moves=[]
            try:
                while b.outcome(claim_draw=False) is None:
                    q=e.query(b,'position startpos moves '+' '.join(hist),c.GAME_BUDGET)
                    u=q['bestmove'];need(u==q['completed_move'],'unaligned continuation')
                    m=dict(q,uci=u,policy='BESTMOVE_SINGLE_NATIVE_5K')
                    if q['nodes']<c.GAME_BUDGET:
                        need(b.legal_moves.count()==1 or q['mate'] not in (None,0),'unexplained early stop')
                        m['early_stop']='SINGLE_LEGAL' if b.legal_moves.count()==1 else 'PROVEN_MATE'
                    b.push(b.parse_uci(u));hist.append(u);moves.append(m);append(e.paths,dict(kind='played',uci=u,orbit=c.orbit(b).hex()))
                o=b.outcome(claim_draw=False);e.close()
            except BaseException:e.abort();raise
            c.immutable(a/f'game-{i:02d}.json',dict(gid=r['game_gids'][i],prefix=r['prefix'],selected_variation=prefix,variation_policy=POLICY,budget=c.GAME_BUDGET,optional_claims='not_claimed',engine_exit_verified=True,moves=moves,result=o.result(),termination=o.termination.name))
        rec=verify_root(d,plan,r['index'],sel,selection_sha,g,_precommit=True);c.immutable(a/'ALL-OBSERVED-ORBIT-HOLDS.json',dict(orbits=rec['observed_orbits'],root_sha=c.digest(r)));c.immutable(a/'COMPLETE.json',rec)
        need(verify_root(d,plan,r['index'],sel,selection_sha,g)==rec,'second verify')
        return rec
    finally:lock.close()
