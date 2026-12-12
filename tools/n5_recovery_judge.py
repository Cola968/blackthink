"""Independent offline evaluation only. Never feed these scores into training."""
from n5_recovery_compare import *
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
names = ['N4b','N5'] + arms + ['razor+corr_hist+singular+cont_hist+node_tm'] + sys.argv[2:]

def load(path):
    return [json.loads(x) for x in path.read_text().splitlines()]

def analyse(e, b, n, move=None):
    info=e.analyse(b,chess.engine.Limit(nodes=n),game=object(),
                   root_moves=[chess.Move.from_uci(move)] if move else None)
    if move and str(info['pv'][0])!=move:
        raise ValueError(move)
    return [str(info['pv'][0]),info['score'].relative.score(mate_score=10000),info['depth']]

def worker(j):
    path=out/f'judge-{j}.jsonl'
    resume=load(path) if path.exists() else []
    with referee() as e, path.open('a') as log:
        for i in range(j,len(cases),3):
            b=chess.Board(cases[i]['fen'])
            if len(resume)>i//3:
                r=resume[i//3]
                if r['i']!=i or r['fen']!=b.fen():
                    raise ValueError('different suite')
            else:
                r=dict(i=i,fen=b.fen(),free=analyse(e,b,100000))
                print(json.dumps(r),file=log,flush=True)
            if not entries:
                continue
            best,cp,_=r['free']
            moves={z['move'] for a in entries.values() for z in a[i]}
            if previous:
                cached,old,scores,deep=previous[i]
                if (cached,old)!=(best,cp):
                    raise ValueError('changed reference')
            else:
                scores,deep={},{}
            for m in sorted(moves-scores.keys()):
                scores[m]=cp if m==best else analyse(e,b,100000,m)[1]
            if any(cp-v>=120 and m not in deep for m,v in scores.items()):
                dm,dc,_=analyse(e,b,500000)
                deep.update({m:[dc,dc if m==dm else analyse(e,b,500000,m)[1]] for m,v in scores.items() if cp-v>=120 and m not in deep})
            results[i]=(best,cp,scores,deep)

def report():
    for name,rows in entries.items():
        for k in (0,1):
            t=collections.Counter()
            for i,line in enumerate(rows):
                best,cp,scores,deep=results[i]
                m=line[k]['move']
                theme=cases[i]['tag']
                t['agree']+=m==best
                t['within']+=cp-scores[m]<=50
                t['flip']+=line[k]['flip']
                t['tb']+=line[k]['tb']
                if cp-scores[m]<=50:
                    t[theme]+=1
                if m in deep:
                    before,after=deep[m]
                    if before>=-150 and before-after>=150:
                        t['gross']+=1
                        t['gross_'+theme]+=1
            print(name,k,round(statistics.mean(x[k]['depth'] for x in rows),2),
                  round(statistics.median(x[k]['nps'] for x in rows)),dict(t))

if __name__=='__main__':
    entries={} if sys.argv[1]=='prepare' else {n:load(out/(n+'-moves.jsonl')) for n in names}
    if any(len(x)!=504 for x in entries.values()):
        raise ValueError('incomplete')
    results=[None]*len(cases)
    previous=json.loads((out/'judged.json').read_text()) if (out/'judged.json').exists() else []
    if sys.argv[1]=='report':
        results=json.loads((out/'judged.json').read_text())
    else:
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(worker,range(3)))
        if entries:
            (out/'judged.json').write_text(json.dumps(results))
    if entries:
        with (out/'stats.log').open('w') as stream, redirect_stdout(stream):
            report()
        print((out/'stats.log').read_text(),end='')
