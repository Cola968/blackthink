"""Aggregates scan-<tag>-<opp>.jsonl (candidate moves, Stockfish 8k nodes). Eval = side-to-move POV before the move (cp, mate=+-10000, capped at +-1000 here).
Definitions: blunder = loss>=150 (judge eval before >= -150, like the 504/515 gate); inaccuracy 50<=loss<150. Phase by non-pawn material count mat(Q9 R5 B3 N3 P1 both sides): >=50 opening/middlegame, 25-49 middlegame/late, <25 endgame.
Game outcome class: L/D/W of candidate. 'Turning move' = first candidate move after which the candidate's eval (own POV, after the move) is <= -150 and never again >= -50."""
import json,sys,glob,collections
from pathlib import Path
H=Path(__file__).parent;tag=sys.argv[1];C=lambda x:max(-1000,min(1000,x))
def phase(m): return 'open/mid(>=50)' if m>=50 else 'mid/late(25-49)' if m>=25 else 'endgame(<25)'
rows_all={}
for f in sorted(H.glob(f'scan-{tag}-*.jsonl')):
    if not (H/(f.stem+'.done')).exists(): continue
    opp=f.stem.split('-',2)[2];rows_all[opp]=[json.loads(l) for l in f.open(encoding='utf-8')]
rep={};errs=[]
for opp,R in rows_all.items():
    games=collections.defaultdict(list)
    for r in R: games[r['g']].append(r)
    ph=collections.defaultdict(lambda:collections.Counter());tot=collections.Counter();turn=[];kinds=collections.Counter();cls=collections.defaultdict(collections.Counter)
    for g,mv in games.items():
        res=mv[0]['res'];k='L' if res==0 else 'W' if res==1 else 'D'
        tot[k]+=1
        for r in mv:
            lb=C(r['loss']);p=phase(r['mat'])
            if r['eval_before']>=-150 and lb>=150:
                ph[k][p]+=1;cls[k]['blunder']+=1
                kinds[(k,'capture' if r['cap'] else 'check' if r['chk'] else 'quiet')]+=1
                errs.append({'tag':tag,'opp':opp,'game':g,'outcome':k,'ply':r['ply'],'move_no':r['move_no'],'phase':p,'fen':r['fen'],'played':r['san'],'played_uci':r['played'],'best_uci':r['best'],'eval_before_cp':C(r['eval_before']),'loss_cp':lb})
            elif lb>=50: cls[k]['inaccuracy']+=1
        # turning move
        ev=[C(r['eval_after']) for r in mv]
        for i,r in enumerate(mv):
            if ev[i]<=-150 and all(e<=-50 for e in ev[i:]):
                turn.append((k,r['ply'],r['move_no'],phase(r['mat']),C(mv[i-1]['eval_after']) if i else 0));break
    rep[opp]={'games':dict(tot),'blunders_by_phase':{k:dict(v) for k,v in ph.items()},'blunder_kinds':{f'{a}:{b}':c for (a,b),c in kinds.items()},
       'class_counts':{k:dict(v) for k,v in cls.items()},
       'turning':{'n':len(turn),'median_move_no':sorted(t[2] for t in turn)[len(turn)//2] if turn else None,'by_phase':dict(collections.Counter(t[3] for t in turn)),
                  'eval_before_turn_median':sorted(t[4] for t in turn)[len(turn)//2] if turn else None}}
(H/f'report-{tag}.json').write_text(json.dumps(rep,indent=1),encoding='utf-8')
errs.sort(key=lambda e:-e['loss_cp']);(H/f'errors-{tag}.json').write_text(json.dumps(errs,indent=0),encoding='utf-8')
for o,d in rep.items(): print(o,json.dumps(d)[:700])
print('error positions',len(errs))
