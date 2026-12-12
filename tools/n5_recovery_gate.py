"""Rebuild unit tests with the selected search and run checks against its PGO binary."""
from n5_recovery_compare import inputs, root, work, sys, sp, out, low, net, chess, shared, json, engine, query

def gates(arm):
    binary=inputs(arm)[0]
    stage=binary.parent
    src=stage/'src'
    clang=work/'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'
    common=[clang,'-std=c++20','-O2','-march=znver3','-pthread','-I'+str(src),'-I'+str(root/'tests')]
    def run(*cmd,**kwargs):
        return sp.run(cmd,creationflags=low,check=True,**kwargs)
    objects=[]
    units='position movegen eval see tt nnue sha256 evaluator search uci'.split()
    if arm=='syzygy':
        units.append('syzygy')
        objects.append(stage/'tb.o')
        common.extend(['-DBT_WITH_FATHOM','-I'+str(out/'Fathom/src')])
        run(sys.executable,stage/'tools/test_n4_syzygy_wdl_oracle.py',
            '--engine',binary,'--net',net,'--tables',work/'syzygy-345','--extended')
    for unit in units:
        obj=stage/(unit+'.o')
        run(*common,'-c',src/(unit+'.cpp'),'-o',obj)
        objects.append(obj)
    for name in ('perft','search','futility_check','uci','n5_recovery'):
        test=stage/('test_'+name+'.exe')
        run(*common,*objects,root/'tests'/('test_'+name+'.cpp'),'-static','-Wl,--stack,33554432','-Wl,--threads=1','-o',test)
        log=test.with_suffix('.log')
        with log.open('w') as f, (root/'tests/data/n5-critical.txt').open() as pv:
            run(test,*([net] if name=='n5_recovery' else []),stdin=pv,stdout=f,stderr=sp.STDOUT,timeout=120)
        print(name,log.read_text().splitlines()[-1],flush=True)
    run(sys.executable,root/'tests/test_see.py',binary)
    with engine(arm) as issue:
        for t in (1,2,4):
            issue(f'setoption name Threads value {t}\nisready','readyok')
            for pos in (chess.STARTING_FEN, *[x['fen'] for x in historic()]):
                query(issue,pos,'movetime 60')
            print('legal SMP bestmoves and PV',t,flush=True)
        issue('setoption name Threads value 1\nsetoption name Hash value 128\nisready','readyok')
        for c in historic():
            for n in (1500000,5000000):
                result=query(issue,c['fen'],'nodes '+str(n))
                print(c['id'],c['historical'],n,result,flush=True)
    return sp.run([sys.executable,root/'tools/n5_regression_suite.py',binary,net,shared],creationflags=low).returncode

def historic():
    for game,ply in [('CX322g2c',34),('CX322g2c',54),('rbVBPFzk',72)]:
        path,=(root.parent/'lichess/pgn').glob('*'+game+'*.pgn')
        with path.open(encoding='utf8') as f:
            g=chess.pgn.read_game(f)
        b=g.board()
        for i,m in enumerate(g.mainline_moves(),1):
            if i==ply:
                yield dict(id=game+'-'+str(i),fen=b.fen(),historical=str(m))
                break
            b.push(m)
        else:
            raise ValueError(game)

if __name__=='__main__':
    sys.exit(gates(sys.argv[1]))
