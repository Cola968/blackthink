"""Read-only N2 historical trajectory audit. Optional output writes EVAL_ONLY keys only."""
import argparse, collections, hashlib, io, json, zipfile
from pathlib import Path
import chess, chess.pgn
from verify_night_selfplay import orbit, sha

EXPECTED='0835026e109520ea397c30c6d832fd7e90ae438c6258674a38b05be08f605f02'
def parse(s):
    f=io.StringIO(s)
    while (g:=chess.pgn.read_game(f)) is not None:
        assert not g.errors
        yield g
def sig(g):
    return tuple(sorted(g.headers.items())),tuple(m.uci() for m in g.mainline_moves())
def main():
    a=argparse.ArgumentParser(); a.add_argument('archive',type=Path);a.add_argument('--out',type=Path);a=a.parse_args()
    assert sha(a.archive)==EXPECTED
    z=zipfile.ZipFile(a.archive);assert z.testzip() is None
    keys=set(); reports={}; all_openings=[]
    for tc in ('1+0.01','3+0.03','10+0.1'):
        p='outputs/n2-2026-12-08/n2-vs-seeq-'+tc
        raw=z.read(p+'.pgn'); state=z.read(p+'.jsonl')
        games=list(parse(raw.decode()));rows=[json.loads(line) for line in state.splitlines()]
        by={r['idx']+1:r for r in rows}; pairs=collections.defaultdict(list); term=collections.Counter();wdl=collections.Counter();k=set(); plies=0
        assert len(rows)==len(by)==100 and len(games)==200
        for g in games:
            h=g.headers; result=h['Result']; pair,side=map(int,h['Round'].split('.'))
            assert h['TimeControl']==tc and {h['White'],h['Black']}=={'candidate','baseline'} and result in ('1-0','0-1','1/2-1/2')
            moves=tuple(g.mainline_moves());b=g.board(); assert b.is_valid(); k.add(orbit(b))
            for move in moves:
                assert not b.is_game_over(claim_draw=False) and move in b.legal_moves
                b.push(move);k.add(orbit(b))
            points=.5 if result=='1/2-1/2' else int((result=='1-0')==(h['White']=='candidate'))
            matches=list(parse(by[pair]['pgn'][side-1]));assert len(matches)==1 and sig(matches[0])==sig(g)
            term[h['Termination']]+=1;wdl[str(float(points))]+=1; plies+=len(moves)
            pairs[pair].append((side,h['White'],moves[:8],points))
        assert set(pairs)==set(range(1,101))
        openings=set()
        for pair,gs in pairs.items():
            gs.sort(); assert len(gs)==2 and [g[0] for g in gs]==[1,2] and gs[0][1]!=gs[1][1] and gs[0][2]==gs[1][2]
            assert by[pair]['game_points']==[g[3] for g in gs] and by[pair]['penta']==round(2*sum(g[3] for g in gs)) and not by[pair]['forfeits']
            assert len(gs[0][2])==8;openings.add(tuple(m.uci() for m in gs[0][2]))
        assert len(openings)==100
        all_openings.append(openings);keys.update(k)
        reports[tc]=dict(games=len(games),pairs=len(pairs),plies=plies,distinct_orbits=len(k),wdl=wdl,terminations=term,pgn_sha256=hashlib.sha256(raw).hexdigest(),jsonl_sha256=hashlib.sha256(state).hexdigest())
    assert all_openings[0]==all_openings[1]==all_openings[2]
    output=''.join(k.hex()+'\n' for k in sorted(keys)).encode()
    report=dict(status='EVAL_ONLY_PARTIAL_HISTORICAL_SCOPE',archive_sha256=EXPECTED,games=600,pairs=300,distinct_openings=100,legal_plies=sum(r['plies'] for r in reports.values()),distinct_orbits=len(keys),keys_sha256=hashlib.sha256(output).hexdigest(),by_tc=reports)
    if a.out:
        with a.out.open('xb') as f:f.write(output)
    print(json.dumps(report,indent=2,sort_keys=True))
if __name__=='__main__':main()
