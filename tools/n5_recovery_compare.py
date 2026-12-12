"""Fixed samples only. No automatic promotion or external games."""
from n5_recovery import *
from n5_accept_w39 import shared, book
import csv
from contextlib import contextmanager
arms = 'razor corr_hist singular cont_hist node_tm probcut syzygy'.split()
with (root/'tests/data/n5_recovery_504.csv').open(newline='') as f:
    cases = [dict(fen=r['fen'],tag=r['category']) for r in csv.DictReader(f)]
if len(cases)!=504 or len({c['fen'] for c in cases})!=504:
    raise ValueError('incomplete suite')
verify()

def inputs(arm):
    binary = live/'blackthink.exe' if arm=='N4b' else exe if arm=='N5' else out/arm/'candidate.exe'
    return binary, live/'N4b-B1.bnn' if arm=='N4b' else net

@contextmanager
def engine(arm):
    binary, weights = inputs(arm)
    with sp.Popen([binary],stdin=sp.PIPE,stdout=sp.PIPE,text=True,creationflags=low) as proc:
        def issue(cmd, stop):
            proc.stdin.write(cmd+'\n')
            proc.stdin.flush()
            result=[]
            for line in proc.stdout:
                result.append(line.strip())
                if line.startswith(stop):
                    return result
            raise RuntimeError(result)
        try:
            uci=issue('uci','uciok')
            opts={'Hash':16,'EvalFile':weights,'Move Overhead':0,'Threads':1,'OwnBook':'false'}
            if arm=='syzygy':
                opts['SyzygyPath']=work/'syzygy-345'
            cmd=''.join(f'setoption name {k} value {v}\n' for k,v in opts.items() if any(x.startswith('option name '+k+' type') for x in uci))
            ack=issue(cmd+'isready','readyok')
            if 'info string EvalFile loaded: hidden 256' not in ack or (arm=='syzygy' and 'info string SyzygyPath loaded' not in ack):
                raise ValueError(ack)
            yield issue
        finally:
            if proc.poll() is None:
                proc.stdin.write('quit\n')
                proc.stdin.flush()
                proc.wait(timeout=10)

def query(issue,fen,limit):
    b=chess.Board(fen)
    issue(f'ucinewgame\nposition fen {fen}\nisready','readyok')
    lines=issue('go '+limit,'bestmove ')
    mv=lines[-1].split()[1]
    infos=[s.split() for s in lines if s.startswith('info depth ') and ' pv ' in s]
    x=infos[-1]
    pv=x[x.index('pv')+1:]
    if pv[0]!=mv:
        raise ValueError((fen,lines))
    for move in pv:
        b.push_uci(move)
    def val(k):
        return int(x[x.index(k)+1]) if k in x else 0
    return dict(move=mv,depth=val('depth'),nps=val('nps'),tb=val('tbhits'),score=x[x.index('score')+1:x.index('score')+3],
                flip=len(infos)>1 and infos[-2][infos[-2].index('pv')+1]!=mv)

def positions(arm):
    target=out/(arm+'-moves.jsonl')
    with engine(arm) as issue, target.open('x') as f:
        for i,c in enumerate(cases):
            print(json.dumps([query(issue,c['fen'],limit) for limit in ('nodes 25000','movetime 12')]),file=f)
    print(arm,'positions done',flush=True)

def match(arm,confirm=False):
    # Pinned tournament convention (actual repetitions, no early claims).
    runner=shared/'sprt.py'
    for path in [runner,book]:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pins[path]:
            raise RuntimeError(path)
    prefix=arm+('-confirm' if confirm else '')
    openings,tc,pairs,reserve=book,'0.6+0.006','30','10'
    if confirm:
        openings,tc,pairs,reserve=out/'confirm-openings.txt','1.5+0.015','60','35'
        lines=[s.strip() for s in book.read_text().splitlines() if s.strip() and not s.startswith('#')]
        if len(set(lines[:90]))!=90:
            raise ValueError('duplicate openings')
        openings.write_text('\n'.join(lines[30:90])+'\n')
    args=[sys.executable,'-u',runner,'--candidate',inputs(arm)[0],'--baseline',exe,
          '--tc',tc,'--concurrency','3','--max-pairs',pairs,'--min-pairs',pairs,
          '--no-sprt-stop','--openings',openings,'--state',out/(prefix+'-pairs.jsonl'),'--pgn',out/(prefix+'.pgn')]
    for side in ['--base-opt','--cand-opt']:
        for opt in ['Hash=16','Threads=1','OwnBook=false','Move Overhead='+reserve,f'EvalFile={net}']:
            args.extend([side,opt])
    if arm=='syzygy':
        args.extend(['--cand-opt','SyzygyPath='+str(work/'syzygy-345')])
    log=out/(prefix+'-pairs.log')
    with log.open('x') as f:
        sp.run(args,stdout=f,stderr=sp.STDOUT,check=True,creationflags=low)
    print(arm,*log.read_text().splitlines()[-4:],flush=True)

if __name__=='__main__':
    for arm in sys.argv[2:]:
        {'positions':positions,'match':match,'confirm':lambda a:match(a,True)}[sys.argv[1]](arm)
