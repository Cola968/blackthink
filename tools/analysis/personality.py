"""Blackthink personality & statistics from existing external-calibration PGNs (A5, A6F, A8F; 6 opponents x 100 games each) + existing Stockfish scans (A6F, A8F).
No new engine/Stockfish computation: only python-chess replay of the PGNs (single core, light). Forced opening = first 8 plies (paired-opening file, identical in both games of a pair; verified);
everything from ply 9 on is a free choice. Style numbers are given per opponent and macro-averaged over the 6 opponents (equal weight = opponent-strength normalised),
split by colour and by game-length bucket. Descriptive statistics only: no strength claim, no engine change."""
import chess,chess.pgn,json,gzip,sys,statistics as S,collections as C
from pathlib import Path
H=Path(__file__).resolve().parents[2]/'docs/V0.5/artifacts';G=H/'n6-a8f-games';A=H/'n6-a8f-analysis';OUT=H/'n6-personality';OUT.mkdir(exist_ok=True)
OPP=['stash-30','stash-33','stash-37','sonnet-5.5','opus-5.5','fable-5.2'];NETS=['a5','a6f','a8f'];V={1:1,2:3,3:3,4:5,5:9}
mat=lambda b,c:sum(V[t]*len(b.pieces(t,c)) for t in V)
def npm(b):return sum(V[t]*len(b.pieces(t,c)) for c in(1,0) for t in(2,3,4,5))
def mate_class(b,last):
    k=b.king(b.turn);pc=b.piece_at(last.to_square);ch=list(b.checkers());kr=chess.square_rank(k);kf=chess.square_file(k)
    edge='corner' if kr in(0,7) and kf in(0,7) else 'edge' if kr in(0,7) or kf in(0,7) else 'centre'
    own=sum(1 for sq in b.attacks(k) if (p:=b.piece_at(sq)) and p.color==b.turn)
    pat='smothered' if pc.piece_type==2 and own>=chess.popcount(int(b.attacks(k)))-0 and own>=3 else 'back-rank' if pc.piece_type in(4,5) and kr in(0,7) and own>=2 else 'double-check' if len(ch)>1 else pc.symbol().upper()+'-mate'
    return {'pattern':pat,'piece':chess.piece_name(pc.piece_type),'king_zone':edge}
def load_scan(net,opp):
    p=A/f'scan-{net}-{opp}.jsonl.gz'
    if not p.exists():return None
    d=C.defaultdict(list)
    for l in gzip.open(p,'rt',encoding='utf-8'):
        r=json.loads(l);d[r['g']].append((r['move_no'],r['eval_before']))
    return d
def endgame_type(b):
    t=C.Counter(p.piece_type for p in b.piece_map().values() if p.piece_type in(2,3,4,5));return ''.join(chess.piece_symbol(x).upper()+str(t[x]) for x in(5,4,3,2) if t[x]) or 'pawns'
def analyse(net,opp):
    pgn=open(G/f'ext-h512-{net}-{opp}.pgn',encoding='utf-8');scan=load_scan(net,opp);games=[];gi=0
    while (g:=chess.pgn.read_game(pgn)) is not None:
        gi+=1;bw=g.headers['White']=='candidate';res=g.headers['Result'];sc={'1-0':1,'0-1':0}.get(res,.5);sc=sc if bw else 1-sc if res in('1-0','0-1') else .5
        b=g.board();moves=list(g.mainline_moves());own=[];seq=[b.copy()];info={'g':gi,'white':bw,'res':sc,'plies':len(moves),'term':g.headers.get('Termination','')}
        cnt=C.Counter();castle=None;first_free=None;minp=0;mob=[];sac=[];bal=[];mp=[];ep=[]
        for i,m in enumerate(moves):
            mine=(b.turn==chess.WHITE)==bw;free=i>=8
            bal.append(mat(b,bw)-mat(b,not bw))
            if mine and free:
                if first_free is None:first_free=b.san(m)
                cnt['free_moves']+=1;cnt['cap']+=b.is_capture(m);cnt['chk']+=b.gives_check(m)
                pt=b.piece_type_at(m.from_square);cnt['pawn']+=pt==1;cnt['kingmoves']+=pt==6
                if b.is_castling(m) and castle is None:castle=('K' if chess.square_file(m.to_square)>4 else 'Q',i//2+1)
                if m.promotion:cnt['promo']+=1;cnt['underpromo']+=m.promotion!=5
                rk=chess.square_rank(m.to_square);adv=rk if bw else 7-rk
                if pt==1 and adv>=5:cnt['pawn_adv_r6']+=1
                if 10<=i//2+1<=30:mob.append(b.legal_moves.count())
                if pt==5 and b.is_capture(m)==False and i//2+1<=15:cnt['early_queen_moves']+=1
            b.push(m);seq.append(b.copy())
            if b.is_checkmate():info['mate']=mate_class(b,m);info['mated_side']='opp' if mine else 'blackthink';info['mate_by_black']=not mine
        bal.append(mat(b,bw)-mat(b,not bw))
        # sacrifices: after own free move + opp reply balance dropped >=2 vs before the move; compensated if regained within 6 plies
        for i,m in enumerate(moves):
            mine=(i%2==0)==bw
            if mine and i>=8 and i+8<len(bal):
                d=bal[i+2]-bal[i]  # material swing after own move + opponent reply (own POV)
                if d<=-3:
                    keep=bal[i+8]-bal[i]  # still down after 8 plies?
                    sac.append({'ply':i+1,'san':seq[i].san(m),'loss':-d,'regained_in_6':keep>=-1,'unrecovered':keep<=-2,'fen':seq[i].fen()})
        info.update({'free_first_move':first_free,'castle':castle,'cnt':dict(cnt),'mobility_mean':round(S.mean(mob),1) if mob else None,'sacrifices':sac,'max_bal':max(bal),'min_bal':min(bal)})
        # endgame: first position with npm<=14 and no queens... record type & result
        for j,bd in enumerate(seq):
            if npm(bd)<=16 and not bd.pieces(5,1) and not bd.pieces(5,0) and j>=20:info['endgame']={'ply':j,'type':endgame_type(bd),'mat_bal':mat(bd,bw)-mat(bd,not bw)};break
        if scan is not None and gi in scan:
            ev=[e for _,e in scan[gi]];info['eval_max']=max(ev);info['eval_min']=min(ev);info['eval_ge200_moves']=sum(e>=200 for e in ev);info['eval_le_m200_moves']=sum(e<=-200 for e in ev)
        info['moves_san']=None;info['pgn']=str(g).split('\n\n')[-1][:0];games.append((info,g))
    return games
def agg(rows):
    n=len(rows);f=lambda k:sum(r['cnt'].get(k,0) for r in rows);fm=max(1,f('free_moves'))
    sc=S.mean(r['res'] for r in rows)
    return {'games':n,'score':round(sc,3),'W/D/L':[sum(r['res']==1 for r in rows),sum(r['res']==.5 for r in rows),sum(r['res']==0 for r in rows)],'mean_plies':round(S.mean(r['plies'] for r in rows),1),
     'per100_free_moves':{'captures':round(100*f('cap')/fm,1),'checks':round(100*f('chk')/fm,1),'pawn_moves':round(100*f('pawn')/fm,1),'king_moves':round(100*f('kingmoves')/fm,1),'advanced_pawn_moves_r6+':round(100*f('pawn_adv_r6')/fm,1)},
     'mobility_mean_m10_30':round(S.mean([r['mobility_mean'] for r in rows if r['mobility_mean']]),1),
     'material_deficit_events_per_game':round(sum(len(r['sacrifices']) for r in rows)/n,3),'material_deficit_events_unrecovered_per_game':round(sum(1 for r in rows for s in r['sacrifices'] if not s['regained_in_6'])/n,3),
     'castling':{'K':sum(1 for r in rows if r['castle'] and r['castle'][0]=='K'),'Q':sum(1 for r in rows if r['castle'] and r['castle'][0]=='Q'),'none':sum(1 for r in rows if not r['castle']),'median_move':S.median([r['castle'][1] for r in rows if r['castle']]) if any(r['castle'] for r in rows) else None},
     'underpromotions':f('underpromo'),'promotions':f('promo')}
def main():
    out={'method':__doc__.split('\n')[0],'forced_opening_plies':8,'nets':{}};allg={}
    for net in NETS:
        per={};games=[]
        for o in OPP:
            gs=analyse(net,o);rows=[x for x,_ in gs];per[o]=agg(rows);games+= [(o,x,g) for x,g in gs]
        rows=[x for _,x,_ in games]
        N={'per_opponent':per,'overall_pooled':agg(rows)}
        # macro average (opponent-normalised) of key style metrics
        mk=lambda f:round(S.mean(f(per[o]) for o in OPP),2)
        N['macro_avg_over_opponents']={'score':mk(lambda p:p['score']),'captures_per100':mk(lambda p:p['per100_free_moves']['captures']),'checks_per100':mk(lambda p:p['per100_free_moves']['checks']),'pawn_moves_per100':mk(lambda p:p['per100_free_moves']['pawn_moves']),'mobility':mk(lambda p:p['mobility_mean_m10_30']),'material_deficit_events_per_game':mk(lambda p:p['material_deficit_events_per_game']),'mean_plies':mk(lambda p:p['mean_plies'])}
        for col,flag in(('white',True),('black',False)):N['by_colour_'+col]=agg([r for r in rows if r['white']==flag])
        for lab,lo,hi in(('<=80',0,80),('81-160',81,160),('>160',161,999)):
            rr=[r for r in rows if lo<=r['plies']<=hi];N['by_length_'+lab]=agg(rr) if rr else None
        # opening (free) stats
        fm=C.Counter((r['white'],r['free_first_move']) for r in rows);N['first_free_move']={('white' if w else 'black'):C.Counter({m:c for (ww,m),c in fm.items() if ww==w}).most_common(8) for w in(True,False)}
        # endgames
        eg=[r for r in rows if r.get('endgame')];N['endgames']={'reached_share':round(len(eg)/len(rows),3),'score_when_reached':round(S.mean(r['res'] for r in eg),3) if eg else None,
            'types':{t:{'n':sum(1 for r in eg if r['endgame']['type']==t),'score':round(S.mean(r['res'] for r in eg if r['endgame']['type']==t),3)} for t,_ in C.Counter(r['endgame']['type'] for r in eg).most_common(6)}}
        # conversion / comebacks (needs scan)
        sc=[r for r in rows if 'eval_max' in r]
        if sc:
            W=[r for r in sc if r['eval_ge200_moves']>=5];L=[r for r in sc if r['eval_le_m200_moves']>=5]
            N['conversion']={'games_with_>=5_moves_at_+200cp':len(W),'converted_win':sum(r['res']==1 for r in W),'drawn':sum(r['res']==.5 for r in W),'lost':sum(r['res']==0 for r in W)}
            N['comebacks']={'games_with_>=5_moves_at_-200cp':len(L),'won':sum(r['res']==1 for r in L),'drawn':sum(r['res']==.5 for r in L),'lost':sum(r['res']==0 for r in L)}
        else:N['conversion']=N['comebacks']='not available (no existing Stockfish scan for this net; none was computed to keep the machine quiet)'
        # lengths, fastest wins, mates
        wins=sorted([(r['plies'],o,r['g']) for o,r,_ in games if r['res']==1]);N['fastest_wins']=[{'plies':p,'opp':o,'game':g} for p,o,g in wins[:5]]
        N['length']={'mean_win':round(S.mean([p for p,_,_ in wins]),1) if wins else None,'mean_loss':round(S.mean([r['plies'] for _,r,_ in games if r['res']==0]),1),'mean_draw':round(S.mean([r['plies'] for _,r,_ in games if r['res']==.5]),1)}
        mates=[r for r in rows if 'mate' in r];N['mates']={'delivered_by_blackthink':dict(C.Counter(f"{r['mate']['pattern']}/{r['mate']['piece']}/{r['mate']['king_zone']}" for r in mates if not r['mate_by_black'])),'suffered':dict(C.Counter(f"{r['mate']['pattern']}/{r['mate']['piece']}/{r['mate']['king_zone']}" for r in mates if r['mate_by_black']))}
        out['nets'][net]=N;allg[net]=games
    # spectacle ranking (A8F): transparent score
    sp=[]
    for o,r,g in allg['a8f']:
        s=0;why=[]
        ns=[x for x in r['sacrifices'] if x['unrecovered']]
        if r['res']>=.5 and ns:s+=2*min(len(ns),4);why.append(f'{len(ns)} unrecovered material deficit(s) >=3 in a game not lost')
        if r['res']==1 and r.get('eval_min',0)<=-300:s+=8;why.append(f"comeback from {r['eval_min']} cp")
        if r['res']>=.5 and r.get('eval_min',0)<=-300 and r['res']==.5:s+=3;why.append('saved from <=-300 cp')
        if r['res']==1 and r['plies']<=70:s+=4;why.append(f"fast win ({r['plies']} plies)")
        if r['res']==1:s+=2
        if r['cnt'].get('underpromo'):s+=5;why.append('underpromotion')
        if r.get('mate') and not r['mate_by_black']:s+=3;why.append('mate: '+r['mate']['pattern'])
        if r['res']==1 and o in('opus-5.5','fable-5.2','sonnet-5.5','stash-37'):s+=3;why.append('win vs strong opponent '+o)
        if r['plies']>=200:s+=1;why.append('marathon')
        sp.append((s,o,r['g'],g,why,r['plies'],r['res']))
    sp.sort(key=lambda x:(-x[0],x[5]));top=sp[:10]
    with open(OUT/'a8f-top10-games.pgn','w',encoding='utf-8') as f:
        for rank,(s,o,gi,g,why,pl,res) in enumerate(top,1):
            g.headers['Rank']=str(rank);g.headers['SpectacleScore']=str(s);g.headers['SpectacleWhy']='; '.join(why);g.headers['Opponent']=o;g.headers['BlackthinkNet']='h512-a8f';print(g,file=f,end='\n\n')
    out['a8f_top10']=[{'rank':i+1,'score':s,'opponent':o,'game_no_in_file':gi,'plies':pl,'blackthink_score':res,'why':why} for i,(s,o,gi,g,why,pl,res) in enumerate(top)]
    out['spectacle_formula']='+2 per unrecovered >=3-point material deficit (max 4) in a game not lost, +8 comeback win from <=-300cp (Stockfish scan), +3 save, +4 win<=70 plies, +2 win, +5 underpromotion, +3 mate delivered, +3 win vs strong opponent, +1 >=200 plies'
    (OUT/'personality-stats.json').write_text(json.dumps(out,indent=1,default=str));print('done')
main()
