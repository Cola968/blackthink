"""Single-core Stockfish scan of all candidate (Blackthink) games vs external engines.
For each position (candidate to move): SF best move + score (side to move POV) at fixed nodes; loss of the candidate's actual move = s_before + s_after
(s_after from the opponent's POV). Output: one JSON line per candidate move with fen, played, best, loss, eval, phase info. Fixed nodes -> deterministic, no clock dependence.
Usage: a8f_scan.py <tag a6f|a8f> <opp> [nodes]  (Threads 1, Hash 64; run at BelowNormal priority)."""
import sys,json,chess,chess.pgn,chess.engine
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
tag,opp=sys.argv[1],sys.argv[2];nodes=int(sys.argv[3]) if len(sys.argv)>3 else 8000
pgn=W/'gen2-run'/'sprt'/f'ext-h512-{tag}-{opp}.pgn';out=W/'gen2-run'/'analysis'/f'scan-{tag}-{opp}.jsonl'
sf=chess.engine.SimpleEngine.popen_uci(str(W/'stockfish/stockfish/stockfish-windows-x86-64-universal.exe'));sf.configure({'Threads':1,'Hash':64})
lim=chess.engine.Limit(nodes=nodes);MATE=10000
def ev(b):
    i=sf.analyse(b,lim);s=i['score'].pov(b.turn).score(mate_score=MATE);pv=i.get('pv',[]);return s,(pv[0] if pv else None)
def mat(b):
    v={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9}
    return sum(v[p.piece_type] for p in b.piece_map().values() if p.piece_type in v)
f=open(pgn,encoding='utf-8',errors='ignore');gi=0
with open(out,'w',encoding='utf-8') as o:
    while True:
        g=chess.pgn.read_game(f)
        if g is None:break
        gi+=1;h=g.headers;cw=h['White']=='candidate';res=h['Result'];b=g.board()
        sc={'1-0':1,'0-1':0,'1/2-1/2':.5}[res];sc=sc if cw else 1-sc
        s_before=None;best=None
        for ply,m in enumerate(g.mainline_moves()):
            mine=(b.turn==chess.WHITE)==cw
            if s_before is None: s_before,best=ev(b)
            fen=b.fen();mv=b.san(m);piece_cap=b.is_capture(m);chk=b.gives_check(m);mt=mat(b);nm=b.fullmove_number
            b.push(m)
            if b.is_game_over(): break
            s_after,nbest=ev(b)
            if mine:
                loss=s_before+s_after  # >0: candidate gave up value
                o.write(json.dumps({'g':gi,'res':sc,'cw':cw,'ply':ply,'move_no':nm,'fen':fen,'played':m.uci(),'san':mv,'best':best.uci() if best else None,
                  'eval_before':s_before,'eval_after':-s_after,'loss':loss,'cap':piece_cap,'chk':chk,'mat':mt})+'\n')
            s_before,best=s_after,nbest
sf.quit();print('done',tag,opp,gi)
