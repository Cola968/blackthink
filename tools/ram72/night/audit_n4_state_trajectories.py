"""Recover N4 partial state ledgers' embedded evaluation trajectories; filter-only."""
import argparse, base64, collections, hashlib, io, json, sqlite3, sys
from pathlib import Path
import numpy as np
import chess, chess.pgn
from verify_night_selfplay import orbit, sha

FILES={
'N4_CorrHist_10p0.1':('2ff87b897751b3658513ddb97639d08832f33c174fd27368534e2cdac81feebb','b81559aa16572b152ca6b8e6d3dfc8a4207f85e18041cb2df19927ecdfffeaa2',25),
'N4_Futility_10p0.1':('e24d63abea2cd11a93d4eedecdadadf2e88c0e0536459659fe6e87beb6fa071c','7d7c0ae6615ab337cc0cbc07c890915b6fd906903a8721c8d664ebdba8697685',135)}
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def report_one(data,checkpoint,n):
    keys=set();idx=set();plies=0;term=collections.Counter();wdl=collections.Counter();penta=collections.Counter()
    rows=[json.loads(line) for line in data.splitlines()]
    assert len(rows)==n and checkpoint['pairs']==checkpoint['state_lines']==n
    for row in rows:
        i=row['idx']; assert i>=0 and i not in idx;idx.add(i)
        assert not row['forfeits'] and len(row['pgn'])==2
        scores=[];openings=[];colours=[]
        for side,raw in enumerate(row['pgn'],1):
            f=io.StringIO(raw);g=chess.pgn.read_game(f);assert g and not g.errors and chess.pgn.read_game(f) is None
            h=g.headers;assert h['Round']==f'{i+1}.{side}' and {h['White'],h['Black']}=={'candidate','baseline'} and h['TimeControl']=='10+0.1'
            result=h['Result'];assert result in ('1-0','0-1','1/2-1/2')
            moves=tuple(g.mainline_moves());b=g.board();assert b.is_valid();keys.add(orbit(b))
            for move in moves:
                assert not b.is_game_over(claim_draw=False) and move in b.legal_moves
                b.push(move);keys.add(orbit(b))
            assert len(moves)>=8;openings.append(moves[:8]);colours.append(h['White'])
            points=.5 if result=='1/2-1/2' else int((result=='1-0')==(h['White']=='candidate'))
            scores.append(points);wdl[str(float(points))]+=1;term[h['Termination']]+=1;plies+=len(moves)
        assert openings[0]==openings[1] and colours[0]!=colours[1] and scores==row['game_points'] and row['penta']==round(2*sum(scores))
        penta[row['penta']]+=1
    assert [wdl[str(float(x))] for x in (1,.5,0)]==checkpoint['wdl'] and [penta[x] for x in range(5)]==checkpoint['penta']
    return keys,dict(pairs=n,games=2*n,plies=plies,wdl=wdl,terminations=term,distinct_orbits=len(keys),contiguous_pairs=checkpoint['contiguous_pairs'],max_opening_idx=max(idx))
def main():
    a=argparse.ArgumentParser();a.add_argument('source',type=Path);a.add_argument('--stdin-size',type=int);a.add_argument('--prior',type=Path,required=True);a.add_argument('--current',type=Path,required=True);a.add_argument('--db',type=Path);a.add_argument('--out',type=Path);a.add_argument('--new-out',type=Path);a=a.parse_args()
    payload=json.loads(sys.stdin.buffer.read(a.stdin_size)) if a.stdin_size else None
    allkeys=set(); reports={}
    for name,(expected,exp_ckpt,n) in FILES.items():
        data=base64.b64decode(payload[name+'.jsonl']) if payload else (a.source/(name+'.state.jsonl')).read_bytes()
        ckpt=base64.b64decode(payload[name+'.ckpt.json']) if payload else (a.source/(name+'.state.ckpt.json')).read_bytes()
        assert hashlib.sha256(data).hexdigest()==expected and hashlib.sha256(ckpt).hexdigest()==exp_ckpt
        k,r=report_one(data,json.loads(ckpt),n);allkeys.update(k);reports[name]=dict(r,jsonl_sha256=expected,ckpt_sha256=exp_ckpt)
    ks=sorted(allkeys);d=np.fromiter((digest(k) for k in ks),dtype='<u8')
    def in_union(path):
        arr=np.memmap(path,mode='r',dtype='<u8');i=np.searchsorted(arr,d);return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==d)
    prior=in_union(a.prior);current=in_union(a.current);assert not np.any(prior&~current)
    new=[k for k,exists in zip(ks,current) if not exists]
    oldrows=0;newrows=0
    if a.db:
        with sqlite3.connect(f'file:{a.db}?mode=ro',uri=True) as db:
            total=db.execute('SELECT count(*) FROM seen').fetchone()[0]
            for k,existing in zip(ks,current):
                if db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():
                    oldrows+=1;newrows+=int(not existing)
    def hexlines(keys):return ''.join(k.hex()+'\n' for k in keys).encode()
    full=hexlines(ks);fresh=hexlines(new)
    for path,b in ((a.out,full),(a.new_out,fresh)):
        if path:
            with path.open('xb') as f:f.write(b)
    print(json.dumps(dict(status='EVAL_ONLY_PARTIAL_HISTORICAL_STATE_SCOPE',reports=reports,total_games=sum(r['games'] for r in reports.values()),legal_plies=sum(r['plies'] for r in reports.values()),distinct_orbits=len(ks),prior_ABC_members=int(prior.sum()),prior_ABC_missing=len(ks)-int(prior.sum()),current_members=int(current.sum()),new_missing=len(new),full_sha256=hashlib.sha256(full).hexdigest(),new_sha256=hashlib.sha256(fresh).hexdigest(),db_rows=total if a.db else None,db_matches=oldrows,db_new_matches=newrows),indent=2,sort_keys=True))
if __name__=='__main__':main()
