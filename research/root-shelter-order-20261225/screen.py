#!/usr/bin/env python3
"""One CPU worker, fixed node games, complete pair uncertainty, no timed claims."""
import pathlib,sys,hashlib,math,statistics,json,chess,chess.pgn,chess.engine
D=pathlib.Path(__file__).parent.resolve()
B=next((D.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines').glob('00*')).resolve()
sys.path.insert(0,str(D.parent/'loss'));from analyze import opts
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(B/'blackthink')=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
assert sha(B/'blackthink.bnn')=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
rows=[l.split('\t') for l in (D/'openings.tsv').read_text().splitlines()]
assert len(rows)==len(set(fen for fen,_ in rows))==32
eng=[chess.engine.SimpleEngine.popen_uci(str(exe),cwd=B) for exe in (B/'blackthink',D/'blackthink-1')]
try:
    for e in eng:e.configure({**opts,'EvalFile':str(B/'blackthink.bnn')})
    out=[];full_paths=set()
    with (D/'GAMES.pgn').open('w') as f,(D/'GAMES.jsonl').open('w') as s:
        for i,(fen,hist) in enumerate(rows):
            for cw in (True,False):
                b=chess.Board();g=chess.pgn.Game();node=g
                for u in hist.split():
                    m=chess.Move.from_uci(u);node=node.add_variation(m);b.push(m)
                assert b.fen(en_passant='fen')==fen;token=object();nodes=0
                g.headers.update({'White':'candidate' if cw else 'base','Black':'base' if cw else 'candidate','Round':f'{i+1}.{1 if cw else 2}','NodeLimit':'5000'})
                for ply in range(300):
                    if b.outcome(claim_draw=True):break
                    res=eng[int(b.turn==cw)].play(b,chess.engine.Limit(nodes=5000),game=token,info=chess.engine.INFO_BASIC)
                    assert res.move in b.legal_moves; nodes+=res.info.get('nodes',0)
                    node=node.add_variation(res.move);b.push(res.move)
                result=b.outcome(claim_draw=True);score=None if result is None else .5 if result.winner is None else float(result.winner==cw)
                g.headers['Result']=result.result() if result else '*';g.headers['Termination']=result.termination.name if result else 'PLY_CAP'
                f.write(str(g)+'\n\n');f.flush();full_paths.add(tuple(m.uci() for m in b.move_stack))
                rec={'pair':i,'candidate_white':cw,'score':score,'result':g.headers['Result'],'reason':g.headers['Termination'],'plies':b.ply(),'last_reported_node_sum':nodes}
                s.write(json.dumps(rec)+'\n');s.flush();out.append(rec)
            print(i+1,out[-2]['result'],out[-1]['result'],flush=True)
    pairs=[(out[i]['score']+out[i+1]['score'])/2 for i in range(0,len(out),2) if out[i]['score'] is not None and out[i+1]['score'] is not None]
    mean=statistics.mean(pairs) if pairs else None
    e=lambda x:400*math.log10(x/(1-x)) if 0<x<1 else None
    se=statistics.stdev(pairs)/math.sqrt(len(pairs)) if len(pairs)>1 else None
    report={'games':len(out),'complete_pairs':len(pairs),'unique_openings':len(rows),'unique_full_paths':len(full_paths),'censored':sum(r['score'] is None for r in out),'WDL':[sum(r['score']==v for r in out) for v in (1,.5,0)],'score':mean,'screen_elo':e(mean) if mean else None,'paired_95_ci':[e(mean-1.96*se),e(mean+1.96*se)] if se is not None else None,'penta':[sum(v==i/4 for v in pairs) for i in range(5)],'base_sha256':sha(B/'blackthink'),'candidate_sha256':sha(D/'blackthink-1'),'panel_sha256':sha(D/'openings.tsv'),'pgn_sha256':sha(D/'GAMES.pgn'),'state_sha256':sha(D/'GAMES.jsonl'),'notes':'32 unique openings, color reversal, 5k fixed nodes, no claim of Elo or timing, cap results censored, complete-pair normal intervals only. Neither external calibration nor full sealed-path independence.'}
    (D/'SCREEN-REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
finally:
    for e in eng:e.quit()
