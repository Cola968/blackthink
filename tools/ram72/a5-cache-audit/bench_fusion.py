import os,random,hashlib,struct,json,time,statistics,pathlib,sys
import chess,chess.engine
p=pathlib.Path('.').resolve(); b=(p/'../night/handover-g3/g3-e04.bnn').read_bytes()
H=768; NTH=9216; end=48+(6144+1)*H*2
rng=random.Random(1370)
def make(name, width):
    rng2=random.Random(1730)
    tab=bytes(255 if i%19==0 else 1 if i%19==1 else 0 for i in range(256))
    t=b''.join(rng2.randbytes(width).translate(tab)+bytes(H-width) for _ in range(NTH))
    payload=b[48:end]+t+b[end:]
    f=p/(name+'.bnn'); f.write_bytes(b'BTN5'+b[4:16]+struct.pack('<I',NTH)+hashlib.sha256(payload).digest()+payload)
    return f
files={'zero':make('zero',0),'half':make('half',384),'full':make('full',768),'quarter':make('quarter',192)}
boards=[]
manifest=json.loads((p/'../xrq-g3/cost-bench/manifest.json').read_text())
for v in manifest['boards']:
    board=chess.Board()
    for m in v['history']: board.push_uci(m)
    boards.append(board)
def paired(kind,budget,bs):
    engines={}
    rows=[]
    for mode in ('control','fused'):
        env=os.environ.copy();env.pop('BT_A5_FUSED',None)
        if mode=='fused': env['BT_A5_FUSED']='1'
        e=chess.engine.SimpleEngine.popen_uci([str(p/'blackthink-a5')],timeout=30,env=env)
        e.configure({'EvalFile':str(files[kind]),'Threads':1,'Hash':64})
        engines[mode]=e
    try:
        for i,board in enumerate(bs):
            modes=list(engines);rng.shuffle(modes);r={'position':i,'order':modes,'kind':kind}
            for mode in modes:
                t=time.perf_counter();q=engines[mode].play(board,chess.engine.Limit(nodes=budget),game=object(),info=chess.engine.INFO_ALL);s=time.perf_counter()-t
                r[mode]={'move':q.move.uci(),'cp':q.info['score'].relative.score(mate_score=32000),'nodes':q.info['nodes'],'depth':q.info['depth'],'seconds':s}
                assert q.move in board.legal_moves
            assert all(r['control'][k]==r['fused'][k] for k in ('move','cp','nodes','depth')),r
            rows.append(r);print(kind,i+1,flush=True)
            with open('results.jsonl','a') as f:f.write(json.dumps(r)+'\n')
    finally:
        for e in engines.values():e.quit()
    ratios=[r['control']['seconds']/r['fused']['seconds'] for r in rows]
    rng3=random.Random(66); boot=sorted(statistics.median(rng3.choices(ratios,k=len(ratios))) for _ in range(10000))
    return {'pairs':len(rows),'nodes_per_mode':sum(r['control']['nodes'] for r in rows),'median_ratio':statistics.median(ratios),'paired_bootstrap95':[boot[250],boot[9750]],'sha':hashlib.sha256(files[kind].read_bytes()).hexdigest(),'wall_seconds':[sum(r[m]['seconds'] for r in rows) for m in ('control','fused')]}
reports={}
for kind in ('zero','quarter','half','full'):
    reports[kind]=paired(kind,200000 if kind in ('half','full') else 20000,boards if kind in ('half','full') else boards[:7])
    pathlib.Path('report.json').write_text(json.dumps(reports,indent=2))
    print(reports[kind],flush=True)
