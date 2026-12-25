#!/usr/bin/env python3
"""Independent read-only fixed-node gate/replay. No engine execution or raw data export."""
import argparse, csv, hashlib, json, math, random, statistics, collections
from pathlib import Path
import chess, chess.pgn, numpy as np
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def ck(v,msg):
    if not v: raise ValueError(msg)
def key(b):
    def one(x):
        n=bytearray(16)
        for i,(_,p) in enumerate(sorted(x.piece_map().items())): n[i//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(i%2))
        return int(x.occupied).to_bytes(8,'little')+bytes(n)+bytes([0 if x.turn else 1])
    return hashlib.sha256(min(one(b),one(b.transform(chess.flip_horizontal)),one(b.mirror()),one(b.mirror().transform(chess.flip_horizontal)))).hexdigest()
def readtsv(p):
    with p.open() as f:return list(csv.DictReader(f,delimiter='\t'))
def pgn_paths(p):
    ans={}
    with p.open() as f:
        while (g:=chess.pgn.read_game(f)) is not None:
            ck(not g.errors and g.headers.get('Round') not in ans,'PGN errors/duplicate Round')
            ans[g.headers['Round']]=(tuple(m.uci() for m in g.mainline_moves()),g.headers['Result'])
    return ans
def fixed_power(penta,delta_elo=6,alpha_z=1.95996398454,power_z=.84162123357):
    ck(len(penta)==5 and all(type(n)==int and n>=0 for n in penta),'penta')
    scores=[i/4 for i,n in enumerate(penta) for _ in range(n)]
    ck(len(scores)>1 and delta_elo>0,'power input')
    d=1/(1+10**(-delta_elo/400))-.5
    return math.ceil((alpha_z+power_z)**2*statistics.variance(scores)/d**2)
def summarize(records,ids):
    if not ids:return dict(pairs=0)
    bounds=[]
    for i in sorted(ids):
        a,b=[r['score'] for r in records if r['pair']==i]
        bounds.append((sum(x if x is not None else 0 for x in (a,b))/2,sum(x if x is not None else 1 for x in (a,b))/2))
    n=len(bounds); rng=random.Random(606050);l=[];h=[]
    for _ in range(5000):
        ix=rng.choices(range(n),k=n)
        l.append(statistics.mean(bounds[i][0] for i in ix)); h.append(statistics.mean(bounds[i][1] for i in ix))
    lo,hi=statistics.mean(x[0] for x in bounds),statistics.mean(x[1] for x in bounds)
    rs=[r['score'] for r in records if r['pair'] in ids]
    return dict(pairs=n,games=2*n,WDL=[rs.count(x) for x in (1,.5,0)],caps=rs.count(None),score_mid=(lo+hi)/2,score_bounds=[lo,hi],score_interval95=[sorted(l)[125],sorted(h)[4874]])
def duplicate_pairs(records):
    paths=collections.defaultdict(list);starts=collections.defaultdict(set)
    for r in records:
        paths[r['path']].append(r['pair']);starts[r['start']].add(r['pair'])
    return set(i for pp in paths.values() if len(pp)>1 for i in pp)|set(i for pp in starts.values() if len(pp)>1 for i in pp)
def final_gate(records,ids,bad):
    expected={(i,c) for i in ids for c in (0,1)}
    actual=[(r['pair'],r['color']) for r in records]
    ck(len(actual)==len(set(actual)) and set(actual)==expected,'incomplete/duplicate color pairs')
    ck(all(r['score'] in (None,0,.5,1) for r in records),'invalid score')
    bad=set(bad); dup=duplicate_pairs(records)
    return dict(raw=summarize(records,ids),strict_historical=summarize(records,set(ids)-bad),independence_strict=summarize(records,set(ids)-bad-dup),duplicate_path_pairs=len(dup),known_or_overrun_pairs=len(bad),all_strict_excluded_pairs=len(bad|dup),unique_paths=len(set(r['path'] for r in records)))
def u64(s): return int.from_bytes(bytes.fromhex(s)[:8],'little')
def audit(repo,base,seed,contrast):
    p=repo/'day25-expansion/current-wide-v3'/base; rd=p/('RESEARCH-ONLY-E066-SCREEN' if base=='active-width-lr' else 'RESEARCH-ONLY-E062-SCREEN')
    plan=json.loads((rd/'PLAN.json').read_text()); ids=set(plan['seed_pairs'][str(seed)]); cap=plan['node_cap']
    d=rd/f'seed{seed}-{contrast}'; prev=json.loads((d/'REPORT.json').read_text())
    panel=p/'node-screen-openings.jsonl'; ck(sha(panel)==plan['opening_sha256'],'panel hash')
    rows={r['index']:r for r in map(json.loads,panel.open()) if r['index'] in ids}
    ck(set(rows)==ids,'panel IDs')
    ss=[]
    for r in rows.values():
        b=chess.Board();ks=[]
        for i,u in enumerate(r['moves_uci'],1):
            m=chess.Move.from_uci(u);ck(m in b.legal_moves,'panel legality');b.push(m)
            if i>=10:ks.append(key(b))
        ck(len(r['moves_uci'])==12 and ks==r['suffix_keys'] and ks[-1]==r['opening_key'] and b.fen(en_passant='fen')==r['fen'],'canonical suffix')
        ss+=ks
    ck(len(ss)==len(set(ss)),'duplicate panel suffix')
    rec=[]; allkeys=set(ss); actual=pgn_paths(d/'ACTUAL.pgn')
    ck(sha(d/'ACTUAL.pgn')==prev['pgn_sha256'],'PGN hash')
    for w in range(plan['workers']):
        receipt=json.loads((d/f'worker{w}-RECEIPT.json').read_text())
        ck(receipt['exit']==0 and receipt['netA_sha256']==prev['netA_sha256'] and receipt['netB_sha256']==prev['netB_sha256'],'worker receipt')
        for f,h in receipt['files'].items():ck(sha(d/f)==h,'raw hash')
        moves=collections.defaultdict(list)
        for m in readtsv(d/f'worker{w}.moves.tsv'):moves[(int(m['pair']),int(m['candidate_color']))].append(m)
        for r in readtsv(d/f'worker{w}.games.tsv'):
            idx=int(r['pair']);cw=r['candidate_color']=='white';color=int(not cw); rr=rows[idx]
            b=chess.Board()
            ck(r['opening'].split()==rr['moves_uci'] and r['opening_fen']==rr['fen'],'opening mismatch')
            for u in rr['moves_uci']:b.push_uci(u)
            path=list(rr['moves_uci']);keys=[key(b)];mrows=moves.pop((idx,color));cn=tn=over=0
            for j,m in enumerate(mrows):
                ck(not b.is_game_over(claim_draw=False) and int(m['ply'])==j and b.fen(en_passant='fen')==m['fen'] and int(m['candidate'])==int(b.turn==cw),'move log / terminal')
                n=int(m['nodes']);ck(n>0,'node count');over=max(over,n-cap)
                if b.turn==cw:tn+=n
                else:cn+=n
                b.push_uci(m['move']);path.append(m['move']);keys.append(key(b))
            ck(len(mrows)==int(r['plies']) and (cn,tn,over)==(int(r['control_nodes']),int(r['candidate_nodes']),int(r['max_node_overrun'])),'nodes/plies')
            o=b.outcome(claim_draw=False);term=r['termination']
            if o:score=.5 if o.winner is None else float(o.winner==cw);res=o.result()
            elif b.is_fifty_moves() or b.is_repetition(3):score=.5;res='1/2-1/2';ck(term in ('threefold','50move','fifty'),'draw termination')
            else:score=None;res='*';ck(len(mrows)==300 and term=='cap','unproven termination/timeout')
            ck((r['result_candidate']=='*' and score is None) or (score is not None and float(r['result_candidate'])==score),'result')
            ck(actual.pop(f'{idx}.{int(cw)}')==(tuple(path),res),'PGN/TSV replay mismatch')
            allkeys.update(keys);rec.append(dict(pair=idx,color=color,start=key(chess.Board(rr['fen'])),score=score,path=tuple(path),keys=keys,overrun=over,nodes=cn+tn))
        ck(not moves,'orphan move records')
    ck(not actual,'orphan PGN')
    prior=p/'PRIOR-KEYS-LOCAL.txt';ck(sha(prior)==plan['local_prior_sha256'],'prior hash')
    hit={x.strip() for x in prior.open() if x.strip() in allkeys}
    f=repo/'day25-expansion/fresh-pilot'; fresh={r['canonical_sha256'] for r in map(json.loads,(f/'MATCHED-ROWS.jsonl').open())}
    hit|=fresh&allkeys
    q=np.array(sorted({u64(k) for k in allkeys}),dtype='<u8'); hits64=set()
    for path,h in json.loads((f/'OPENINGS-PLAN.json').read_text())['known_lists'].items():
        a=repo/path;ck(sha(a)==h,'known list hash')
        mm=np.memmap(a,dtype='<u8',mode='r')
        for off in range(0,len(mm),262144):
            v=mm[off:off+262144]; loc=np.searchsorted(q,v); ok=loc<len(q)
            hits64.update(v[ok][q[loc[ok]]==v[ok]].tolist())
    hit|={k for k in allkeys if u64(k) in hits64}
    ck(not set(ss)&hit,'panel suffix overlap')
    bad={r['pair'] for r in rec if set(r['keys'])&hit or r['overrun']}
    out=final_gate(rec,ids,bad)
    ck(out['raw']['WDL']==prev['raw']['WDL'] and out['strict_historical']['WDL']==prev['strict']['WDL'] and out['strict_historical']['pairs']==prev['strict']['pairs'] and sum(r['nodes'] for r in rec)==prev['actual_nodes'],'prior report discrepancy')
    out.update(total_nodes=sum(r['nodes'] for r in rec),record_receipt_sha256=sha(d/'REPORT.json'),panel_sha256=sha(panel),base=base,seed=seed,contrast=contrast,scope='read-only fixed-node screen; historical known list only, not global holdout clearance; no rating/Champion claim')
    return out
def timed_forfeit_score(receipt, candidate_color, expected_clock_ns):
    """Clock-only validation for future independent timed screen; not a replay/arbiter.
    Caller must independently reconstruct clocks from full per-turn monotonic trace
    (including declared setup/scheduling/overhead), bind a signed/hashed arbiter
    receipt to pair/color, and exclude harness failures by whole pair.
    """
    ck(receipt.get('arbiter_reason')=='time_forfeit','not a clock adjudication')
    side=receipt.get('side_to_move')
    ck(type(side)==int and side in (0,1) and candidate_color in (0,1),'side values')
    before=receipt.get('clock_before_ns');elapsed=receipt.get('elapsed_ns')
    ck(type(before)==int and type(elapsed)==int and before>0 and elapsed>=before and before==expected_clock_ns,'missing/inconsistent deadline evidence')
    ck(receipt.get('clean_engine_process') is True and receipt.get('harness_error') is False and receipt.get('arbiter_pid',0)>0,'harness failure is not a time loss')
    return float(side!=candidate_color)
def timed_fixture():
    r=dict(arbiter_reason='time_forfeit',side_to_move=0,clock_before_ns=100,elapsed_ns=101,clean_engine_process=True,harness_error=False,arbiter_pid=123)
    ck(timed_forfeit_score(r,0,100)==0 and timed_forfeit_score(r,1,100)==1,'time-loss color attribution')
    for bad in (dict(r,elapsed_ns=99),dict(r,harness_error=True),dict(r,arbiter_reason='crash'),dict(r,clock_before_ns=99)):
        try:timed_forfeit_score(bad,0,100)
        except ValueError:continue
        raise ValueError('accepted invalid time receipt')
    return dict(timed_positive=2,timed_negative_rejected=4,scope='synthetic only; actual E066/E062 fixed node; no timed engine run')
def synthetic():
    r=[dict(pair=0,color=0,start='A',path=('a',),score=1),dict(pair=0,color=1,start='A',path=('a',),score=0),dict(pair=1,color=0,start='B',path=('b',),score=None),dict(pair=1,color=1,start='B',path=('c',),score=1)]
    x=final_gate(r,{0,1},set());ck(x['duplicate_path_pairs']==1 and x['independence_strict']['score_bounds']==[.5,1],'duplicate/censor')
    ck(final_gate(r,{0,1},{1})['independence_strict']['pairs']==0,'whole-pair exclusion')
    bad=0
    for z in (r[:-1],r+[r[0]],r[:2]+[dict(r[2],score=.2),r[3]]):
        try:final_gate(z,{0,1},set())
        except ValueError:bad+=1
    ck(bad==3,'negative fixtures')
    return dict(synthetic_positive=2,negative_rejected=bad,power_6elo_pairs=fixed_power([12,121,312,146,9]))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--repo',type=Path);a=a.parse_args()
    print(json.dumps(dict(**synthetic(),**timed_fixture())))
    if a.repo:
        print(json.dumps(audit(a.repo,'active-width-lr',79,'H768-LR2-vs-H512')))
        print(json.dumps(audit(a.repo,'real-pilot',83,'H768-vs-H512')))
