"""Offline W39 checks. No training output. Run each mode separately."""
import collections, hashlib, json, os, random, statistics, subprocess as sp, sys, time
from pathlib import Path
import chess, chess.engine, chess.pgn
from n5_accept_w39 import root, work, exe, net, live, pins
out = root / 'build/n5/recovery'
out.mkdir(parents=True, exist_ok=True)
sf = work / 'stockfish/stockfish/stockfish-windows-x86-64-universal.exe'
low = getattr(sp, 'BELOW_NORMAL_PRIORITY_CLASS', 0)

def verify():
    for path in (exe, net, live/'blackthink.exe', live/'N4b-B1.bnn', sf):
        want = pins.get(path, '45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0')
        if hashlib.sha256(path.read_bytes()).hexdigest() != want:
            raise ValueError(path)

def referee():
    e = chess.engine.SimpleEngine.popen_uci(str(sf), creationflags=low)
    e.configure({'Threads': 1, 'Hash': 16})
    return e

def select():
    # Preselect without consulting any engine under test.
    pool = {}
    for p in sorted((work/'calibration-v12-strong/run1').glob('anchor-*.pgn')):
        with p.open(encoding='utf8') as f:
            while (g := chess.pgn.read_game(f)):
                if g.errors:
                    raise ValueError(p)
                b = g.board()
                for ply, m in enumerate(g.mainline_moves()):
                    if ply >= 20 and ply % 5 == 0 and b.legal_moves.count() >= 3 and b.halfmove_clock < 70:
                        pool.setdefault(b.epd(), (b.fen(), p.stem, g.headers['Round'], ply))
                    b.push(m)
    rng = random.Random(39)
    rows = list(pool.values())
    rng.shuffle(rows)
    counts = collections.Counter()
    seen = collections.Counter()
    print('pool',len(rows))
    with referee() as e, (out/'suite.jsonl').open('w') as f:
        for i, (fen, game, rnd, ply) in enumerate(rows):
            if seen[game,rnd] >= 4:
                continue
            b = chess.Board(fen)
            with e.analysis(b,chess.engine.Limit(nodes=24000),game=object(),multipv=2) as analysis:
                lines = {}
                for info in analysis:
                    if 'pv' in info and 'score' in info and not (info.get('lowerbound') or info.get('upperbound')):
                        lines[info['depth'],info['multipv']] = info
            d = max((d for d,k in lines if (d,1) in lines and (d,2) in lines), default=0)
            if d < 5:
                continue
            a,z = lines[d,1],lines[d,2]
            cp,second = [x['score'].relative.score(mate_score=10000) for x in (a,z)]
            pv = a['pv']
            m = pv[0]
            if abs(cp)>600 or second>cp or len(pv)<3:
                continue
            quiet = not (b.is_capture(m) or b.gives_check(m) or m.promotion)
            exposed = any(sum(bool(b.attackers(not c,s)) for s in chess.SquareSet(chess.BB_KING_ATTACKS[b.king(c)]))>=2 for c in chess.COLORS)
            if 140 <= cp <= 550:
                tag = 'convert'
            elif quiet and -120<=cp<=30 and second<=cp-55:
                tag = 'quiet_defence'
            elif abs(cp)<=25 and second <= -25:
                tag = 'draw_defence'
            elif exposed and abs(cp)<140:
                tag = 'king'
            elif quiet and abs(cp)<95 and cp-second<=35 and not b.is_check():
                tag = 'strategy'
            elif cp-second>=75 and (b.is_capture(m) or b.gives_check(m) or m.promotion):
                tag = 'tactics'
            else:
                continue
            key = tag, b.turn
            if counts[key]>=42:
                continue
            counts[key]+=1
            seen[game,rnd]+=1
            print(json.dumps(dict(fen=fen,source=[game,rnd,ply],tag=tag,cp=cp,second=second,depth=d,pv=list(map(str,pv)))),file=f,flush=True)
            if sum(counts.values())==504:
                break
    print(i,counts)
    if sum(counts.values())!=504:
        raise RuntimeError("incomplete suite")


def pilot():
    # Keep only aggregates. Never export training rows or reference-engine scores.
    shard = work/'n5-label-arms/armD/S/s-0000.jsonl'
    manifest = json.loads((shard.parents[1]/'resume-manifest.json').read_text())
    if hashlib.sha256(shard.read_bytes()).hexdigest()!=manifest['chunks'][shard.name]['source_sha256']:
        raise ValueError('wrong source')
    group = collections.defaultdict(list)
    games = set()
    with shard.open() as f:
        for line in f:
            r = json.loads(line)
            g = r['game_index']
            if g%20==0 or g in games or r['mate'] is not None:
                continue
            group[r['phase']].append(r['fen'])
            games.add(g)
    print({k:len(v) for k,v in group.items()})
    sample = [fen for rows in group.values() for fen in random.Random(39).sample(rows,64)]
    if len(sample)!=192:
        raise ValueError('expected three phases')
    results = {}
    with chess.engine.SimpleEngine.popen_uci(str(exe),creationflags=low) as e:
        e.configure({'Threads':1,'Hash':16,'OwnBook':False,'EvalFile':str(net)})
        for n in (8000,16000,40000,160000):
            start = time.perf_counter()
            results[n] = []
            for fen in sample:
                b = chess.Board(fen)
                x = e.play(b,chess.engine.Limit(nodes=n),game=object(),info=chess.engine.INFO_ALL)
                if x.move not in b.legal_moves or x.info['pv'][0]!=x.move:
                    raise RuntimeError(fen)
                results[n].append((x.move,x.info['score'].relative.score(),x.info['depth']))
            elapsed = time.perf_counter()-start
            print(n,round(elapsed,3),round(len(sample)/elapsed,2),'pos/s',round(1e6*elapsed/len(sample)/3600,2),'h/M',statistics.mean(x[2] for x in results[n]))
    for n in (8000,16000,40000):
        pairs = list(zip(results[n],results[160000]))
        err = [abs(a[1]-b[1]) for a,b in pairs if None not in (a[1],b[1])]
        print(n,'agree',sum(a[0]==b[0] for a,b in pairs),'cp pairs',len(err),'mae',statistics.mean(err),'median',statistics.median(err),'ge150',sum(x>=150 for x in err))


if __name__ == '__main__':
    verify()
    if sys.argv[1]=='select':
        select()
    elif sys.argv[1]=='pilot':
        pilot()
