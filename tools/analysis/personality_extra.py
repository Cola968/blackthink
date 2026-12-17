"""Blackthink personality, part 2: piece preferences, records, strict sacrifice detector, opening repertoire, record book.
Read-only replay of the existing external-calibration PGNs (A5, A6F, A8F; 6 opponents x 100 games). No engine, single core.
Forced opening = first 8 plies; only free moves (ply 9+) of the candidate (= Blackthink) are analysed. Per-opponent values, macro-averaged over the 6
opponents (equal weight), also split by colour. Descriptive only, no strength claim."""
import chess,chess.pgn,json,statistics as S,collections as C
from pathlib import Path
H=Path(__file__).resolve().parents[2]/'docs/V0.5'
G=H/'artifacts/n6-a8f-games';OUT=H/'artifacts/n6-personality';DOC=H/'N6-PERSONALITY-RECORDS-2026-12-17.md'
OPP=['stash-30','stash-33','stash-37','sonnet-5.5','opus-5.5','fable-5.2'];NETS=['a5','a6f','a8f']
V={1:1,2:3,3:3,4:5,5:9,6:100};PN={1:'pawn',2:'knight',3:'bishop',4:'rook',5:'queen',6:'king'};INIT={1:8,2:2,3:2,4:2,5:1,6:1}
mat=lambda b,c:sum(V[t]*len(b.pieces(t,c)) for t in(1,2,3,4,5))
def see(b,m):
    """static exchange on the destination square for the mover (own POV, points); forced recaptures only, each side may stop."""
    if b.is_en_passant(m):cv=1
    else:
        p=b.piece_at(m.to_square);cv=V[p.piece_type] if p else 0
    pv=V[b.piece_type_at(m.from_square)];sq=m.to_square;b2=b.copy();b2.push(m);d=[cv];on=pv
    while True:
        caps=[x for x in b2.legal_moves if x.to_square==sq and b2.is_capture(x)]
        if not caps:break
        x=min(caps,key=lambda x:V[b2.piece_type_at(x.from_square)]);d.append(on-d[-1]);on=V[b2.piece_type_at(x.from_square)]
        if x.promotion:break
        b2.push(x)
    for k in range(len(d)-1,0,-1):d[k-1]=-max(-d[k-1],d[k])
    return d[0]
def play(net,opp):
    pgn=open(G/f'ext-h512-{net}-{opp}.pgn',encoding='utf-8');out=[];gi=0
    while (g:=chess.pgn.read_game(pgn)) is not None:
        gi+=1;bw=g.headers['White']=='candidate';res=g.headers['Result'];sc={'1-0':1.,'0-1':0.}.get(res,.5);sc=sc if bw else (1-sc if res in('1-0','0-1') else .5)
        mv=list(g.mainline_moves());b=g.board();me=chess.WHITE if bw else chess.BLACK;home=0 if bw else 7
        r={'opp':opp,'g':gi,'white':bw,'res':sc,'plies':len(mv),'free':0,'by':C.Counter(),'cap':0,'chk':0,'castle':None,'promo':0,'kpath':0,'streak':0,'qleft':False,'bp8':False,'bp30':None,'trades':C.Counter(),'sacs':[],'mate':None}
        bal=[];seqboards=[];cur=0;opening=[];myseq=[]
        for i,m in enumerate(mv):
            mine=(b.turn==me);bal.append(mat(b,me)-mat(b,not me));seqboards.append(b.copy())
            if i==8:r['bp8']=len(b.pieces(3,me))>=2
            if i==58:r['bp30']=len(b.pieces(3,me))>=2
            san=b.san(m)
            if i<8:opening.append(san)
            if mine and i>=8:
                pt=b.piece_type_at(m.from_square);r['free']+=1;r['by'][pt]+=1;cap=b.is_capture(m);r['cap']+=cap;r['chk']+=b.gives_check(m)
                if i//2+1<=8:myseq.append(san)
                if b.is_castling(m) and r['castle'] is None:r['castle']=i//2+1
                if m.promotion:r['promo']+=1
                if pt==6 and not b.is_castling(m):r['kpath']+=max(abs(chess.square_file(m.to_square)-chess.square_file(m.from_square)),abs(chess.square_rank(m.to_square)-chess.square_rank(m.from_square)))
                if pt!=1 and not cap:cur+=1;r['streak']=max(r['streak'],cur)
                else:cur=0
                if pt==5 and i//2+1<12 and chess.square_rank(m.from_square)==home and chess.square_rank(m.to_square)!=home:r['qleft']=True
                if not m.promotion and b.is_attacked_by(not me,m.to_square) or (cap and not m.promotion):
                    s=see(b,m)
                    if s<=-2 and not m.promotion:r['sacs'].append({'ply':i+1,'san':san,'see':s,'i':i})
            # minor trades (free plies): capture of minor answered by recapture of minor on same square
            if i>=8 and b.is_capture(m) and not b.is_en_passant(m) and b.piece_type_at(m.to_square) in(2,3) and i+1<len(mv):
                b3=b.copy();b3.push(m);m2=mv[i+1]
                if m2.to_square==m.to_square and b3.is_capture(m2):
                    lost_first=b.piece_type_at(m.to_square);lost_second=b.piece_type_at(m.from_square)
                    if lost_second in(2,3):
                        # first capturer's side lost the capturing minor, victim side lost lost_first
                        if mine:own_lost,opp_lost=lost_second,lost_first
                        else:own_lost,opp_lost=lost_first,lost_second
                        r['trades'][PN[own_lost]+'(own) for '+PN[opp_lost]+'(opp)']+=1
            b.push(m)
        bal.append(mat(b,me)-mat(b,not me))
        if b.is_checkmate() and b.turn!=me:r['mate']=len(mv)
        r['swing']=max((abs(bal[j]-bal[i]) for i in range(8,len(bal)) for j in range(i+1,min(i+7,len(bal)))),default=0)
        # keep only sacrifices still not regained 10 plies later (balance before the move vs after +10 plies; game end counts if shorter)
        ok=[]
        for s in r['sacs']:
            i=s['i'];j=min(i+10,len(bal)-1);after=bal[j]-bal[i]
            if after<=-2 and not(r['mate'] and j==len(bal)-1):s['deficit_after10']=-after;ok.append(s)
            elif r['mate'] and j==len(bal)-1:s['note_mate']=True
        r['sacs']=ok;r['open8']=' '.join(opening);r['myseq']=' '.join(myseq);r['by']=dict(r['by']);r['trades']=dict(r['trades']);out.append(r)
    return out
def macro(rows,f,flt=None):
    """f(list of rows)->value; computed per opponent, macro-averaged; flt selects rows"""
    v=[]
    for o in OPP:
        rr=[r for r in rows if r['opp']==o and (flt is None or flt(r))]
        x=f(rr) if rr else None
        if x is not None:v.append(x)
    return round(S.mean(v),3) if v else None
def pref(rows):
    res={}
    for lab,flt in(('all',None),('white',lambda r:r['white']),('black',lambda r:not r['white'])):
        d={'share_of_free_moves_pct':{},'moves_per_piece_per_game':{}}
        for t in range(1,7):
            d['share_of_free_moves_pct'][PN[t]]=macro(rows,lambda rr,t=t:100*sum(r['by'].get(t,0) for r in rr)/max(1,sum(r['free'] for r in rr)),flt)
            d['moves_per_piece_per_game'][PN[t]]=macro(rows,lambda rr,t=t:sum(r['by'].get(t,0) for r in rr)/len(rr)/INIT[t],flt)
        d['queen_leaves_back_rank_before_move12_pct']=macro(rows,lambda rr:100*sum(r['qleft'] for r in rr)/len(rr),flt)
        d['bishop_pair_at_move30_pct']=macro(rows,lambda rr:(100*sum(1 for r in rr if r['bp30']) /max(1,sum(1 for r in rr if r['bp30'] is not None and r['bp8'])) if any(r['bp30'] is not None and r['bp8'] for r in rr) else None),flt)
        d['bishop_pair_games_eligible_total']=sum(1 for r in rows if r['bp30'] is not None and r['bp8'] and (flt is None or flt(r)))
        tr=C.Counter()
        for o in OPP:
            rr=[r for r in rows if r['opp']==o and (flt is None or flt(r))]
            for r in rr:
                for k,c in r['trades'].items():tr[k]+=c/len(rr)/len(OPP)
        d['minor_trades_per_game_macro']={k:round(v,3) for k,v in sorted(tr.items())}
        res[lab]=d
    return res
REC=[('longest_game_plies',lambda r:r['plies'],1),('most_checks_by_blackthink',lambda r:r['chk'],1),('most_captures_by_blackthink',lambda r:r['cap'],1),('biggest_material_swing_within_6_plies',lambda r:r['swing'],1),
 ('fastest_mate_delivered_plies',lambda r:r['mate'],-1),('earliest_castling_move',lambda r:r['castle'],-1),('latest_castling_move',lambda r:r['castle'],1),('longest_king_walk_squares',lambda r:r['kpath'],1),
 ('most_promotions',lambda r:r['promo'],1),('longest_streak_nonpawn_noncapture_moves',lambda r:r['streak'],1)]
def records(rows):
    o={}
    for name,f,sgn in REC:
        c=[(f(r),r) for r in rows if f(r) is not None and (name!='most_promotions' or f(r)>0)]
        if not c:o[name]=None;continue
        best=(max if sgn==1 else min)(v for v,_ in c);r=next(r for v,r in c if v==best)
        o[name]={'value':best,'opponent':r['opp'],'game_no_in_file':r['g'],'colour':'white' if r['white'] else 'black','result_score':r['res'],'plies':r['plies'],'ties':sum(1 for v,_ in c if v==best)-1}
    return o
def sacs(rows):
    d={}
    for lab,flt in(('all',None),('white',lambda r:r['white']),('black',lambda r:not r['white'])):
        d[lab]={'sacrifices_per_100_games_macro':macro(rows,lambda rr:100*sum(len(r['sacs']) for r in rr)/len(rr),flt),'games_with_sacrifice_pct_macro':macro(rows,lambda rr:100*sum(1 for r in rr if r['sacs'])/len(rr),flt),
         'score_in_games_with_sacrifice_pooled':(lambda x:round(S.mean(r['res'] for r in x),3) if x else None)([r for r in rows if r['sacs'] and (flt is None or flt(r))]),'n_games_with_sacrifice':sum(1 for r in rows if r['sacs'] and (flt is None or flt(r)))}
    d['total_sacrifices']=sum(len(r['sacs']) for r in rows)
    d['by_opponent']={o:{'games_with_sac':sum(1 for r in rows if r['opp']==o and r['sacs']),'sacs':sum(len(r['sacs']) for r in rows if r['opp']==o)} for o in OPP}
    d['games']=[{'opponent':r['opp'],'game_no':r['g'],'colour':'white' if r['white'] else 'black','result_score':r['res'],'sacs':[{'ply':s['ply'],'san':s['san'],'see':s['see'],'deficit_after10':s['deficit_after10']} for s in r['sacs']]} for r in sorted(rows,key=lambda r:(r['res'],r['opp'],r['g'])) if r['sacs']][:80]
    return d
def opening(rows):
    d={'repertoire_moves5_8':{},'per_forced_opening':{}}
    for lab,fl in(('white',True),('black',False)):
        rr=[r for r in rows if r['white']==fl];lines=C.defaultdict(list)
        for r in rr:lines[r['open8']].append(r)
        c=C.Counter(r['myseq'] for r in rr)
        grp={}
        for ln,xs in sorted(lines.items()):
            cc=C.Counter(r['myseq'] for r in xs);grp[ln]={'games':len(xs),'distinct_sequences':len(cc),'top':cc.most_common(3)}
        d['repertoire_moves5_8'][lab]={'games':len(rr),'distinct_sequences':len(c),'top10_overall':c.most_common(10),'forced_lines':len(lines),'per_forced_line':grp,
          'share_of_games_with_most_common_seq_per_line_pct':round(100*S.mean(max(Counter_.values())/sum(Counter_.values()) for Counter_ in (C.Counter(r['myseq'] for r in xs) for xs in lines.values())),1)}
    ln=C.defaultdict(list)
    for r in rows:ln[r['open8']].append(r)
    tab=[]
    for k,xs in ln.items():
        sc=macro(xs,lambda x:S.mean(r['res'] for r in x));tab.append({'forced_line':k,'games':len(xs),'score_macro_over_opponents':sc,'score_as_white':round(S.mean([r['res'] for r in xs if r['white']] or [float('nan')]),3),'score_as_black':round(S.mean([r['res'] for r in xs if not r['white']] or [float('nan')]),3)})
    tab.sort(key=lambda x:x['score_macro_over_opponents'])
    sc=[t['score_macro_over_opponents'] for t in tab]
    d['per_forced_opening_summary']={'distinct_forced_lines':len(tab),'games_per_line_median':S.median(t['games'] for t in tab),'score_min':sc[0],'score_median':S.median(sc),'score_max':sc[-1],'stdev_of_line_scores':round(S.pstdev(sc),3),'worst5':tab[:5],'best5':tab[-5:][::-1]}
    return d
def main():
    out={'method':__doc__.split('\n')[0],'forced_opening_plies':8,'limits':[
     'Sacrifice detector: SEE on the destination square only (least-valuable-attacker recaptures, either side may stop) must be <=-2 for the mover AND the material balance must still be <=-2 relative to before the move 10 plies later (or at game end). Pieces left en prise elsewhere, discovered attacks and pins are not seen; deep tactics that regain material beyond 10 plies are counted as sacrifices; counts are heuristic.',
     'Materials 1/3/3/5/9. Moves per piece = free moves of that type per game / initial number of pieces of that type (promotions ignored). Queen-leaves-back-rank counts only free moves before move 12. Bishop pair retention: games reaching move 30 in which the pair existed after the forced prefix.',
     'King walk = summed king step lengths of free non-castling king moves. Swing = max |change of material balance| within 6 plies. Records are single-game extremes (descriptive, noisy). Minor trade = capture of N/B immediately recaptured by a N/B on the same square (free plies).',
     'Per-forced-opening scores rest on ~12 games per line and net (6 opponents x 2 colours): high noise, descriptive only. No strength claims.'],'nets':{}}
    for net in NETS:
        rows=[];
        for o in OPP:rows+=play(net,o)
        out['nets'][net]={'games':len(rows),'piece_preferences':pref(rows),'records':records(rows),'sacrifices':sacs(rows),'opening':opening(rows)}
        print(net,len(rows),flush=True)
    (OUT/'personality-extra.json').write_text(json.dumps(out,indent=1,default=str),encoding='utf-8');md(out)
def md(o):
    L=['# Blackthink record book and extra personality (N6, 2026-12-17)','','Descriptive statistics from the existing external-calibration PGNs (A5, A6F, A8F; 6 opponents x 100 games). Free moves only (ply 9+). No strength claims. Data: `artifacts/n6-personality/personality-extra.json`, script `tools/analysis/personality_extra.py`.','','## Heuristic limits']+['- '+x for x in o['limits']]
    L+=['','## Piece preferences (macro over 6 opponents, all colours)','','| net | pawn | knight | bishop | rook | queen | king | Q off back rank <m12 | bishop pair @m30 |','|---|---|---|---|---|---|---|---|---|']
    for n,N in o['nets'].items():
        a=N['piece_preferences']['all'];s=a['share_of_free_moves_pct'];L.append(f"| {n} | "+' | '.join(f"{s[p]:.1f}%" for p in('pawn','knight','bishop','rook','queen','king'))+f" | {a['queen_leaves_back_rank_before_move12_pct']:.1f}% | {a['bishop_pair_at_move30_pct']:.1f}% (n={a['bishop_pair_games_eligible_total']}) |")
    L+=['','Moves per piece per game (all): '+'; '.join(f"{n}: "+', '.join(f"{p} {v:.1f}" for p,v in N['piece_preferences']['all']['moves_per_piece_per_game'].items()) for n,N in o['nets'].items()),'','Minor-piece trades per game (own piece for opponent piece):']
    for n,N in o['nets'].items():L.append(f"- {n}: "+', '.join(f"{k} {v:.2f}" for k,v in N['piece_preferences']['all']['minor_trades_per_game_macro'].items()))
    L+=['','By colour (queen early / bishop pair): '+'; '.join(f"{n} W {N['piece_preferences']['white']['queen_leaves_back_rank_before_move12_pct']:.0f}%/{N['piece_preferences']['white']['bishop_pair_at_move30_pct']:.0f}%, B {N['piece_preferences']['black']['queen_leaves_back_rank_before_move12_pct']:.0f}%/{N['piece_preferences']['black']['bishop_pair_at_move30_pct']:.0f}%" for n,N in o['nets'].items())]
    L+=['','## Records (single-game extremes; opponent, game number in PGN file, colour, result for Blackthink)','','| record | '+' | '.join(o['nets'])+' |','|---|'+'---|'*len(o['nets'])]
    for name,_,_ in REC:
        cells=[]
        for N in o['nets'].values():
            r=N['records'][name];cells.append('n/a' if not r else f"{r['value']} ({r['opponent']} #{r['game_no_in_file']}, {r['colour'][0].upper()}, {r['result_score']:g})")
        L.append(f"| {name} | "+' | '.join(cells)+' |')
    L+=['','## Strict sacrifices (SEE <= -2 and still down >= 2 after 10 plies)','','| net | total | per 100 games (macro) | games with sac % | score in those games (pooled, n) |','|---|---|---|---|---|']
    for n,N in o['nets'].items():
        s=N['sacrifices'];a=s['all'];L.append(f"| {n} | {s['total_sacrifices']} | {a['sacrifices_per_100_games_macro']} | {a['games_with_sacrifice_pct_macro']} | {a['score_in_games_with_sacrifice_pooled']} (n={a['n_games_with_sacrifice']}) |")
    L+=['','Listing of the games (first 8 per net; full list in JSON):']
    for n,N in o['nets'].items():
        for g in N['sacrifices']['games'][:8]:L.append(f"- {n} vs {g['opponent']} #{g['game_no']} ({g['colour']}), result {g['result_score']:g}: "+', '.join(f"ply {s['ply']} {s['san']} (SEE {s['see']}, deficit10 {s['deficit_after10']})" for s in g['sacs']))
    L+=['','## Opening repertoire after the forced prefix','']
    for n,N in o['nets'].items():
        p=N['opening']
        for col in('white','black'):
            q=p['repertoire_moves5_8'][col];L.append(f"- {n} {col}: {q['games']} games, {q['forced_lines']} forced lines, {q['distinct_sequences']} distinct own moves 5-8 sequences; most common sequence per forced line covers {q['share_of_games_with_most_common_seq_per_line_pct']}% of games on average; top overall: "+'; '.join(f"`{s}` x{c}" for s,c in q['top10_overall'][:3]))
        u=p['per_forced_opening_summary'];L.append(f"- {n} per forced line ({u['distinct_forced_lines']} lines, median {u['games_per_line_median']} games each): score min {u['score_min']}, median {u['score_median']}, max {u['score_max']}, stdev {u['stdev_of_line_scores']}; worst: "+'; '.join(f"`{t['forced_line']}` {t['score_macro_over_opponents']} (n={t['games']})" for t in u['worst5'][:3])+'; best: '+'; '.join(f"`{t['forced_line']}` {t['score_macro_over_opponents']} (n={t['games']})" for t in u['best5'][:3]))
    L+=['','Note: ~12 games per forced line and net; spread between lines is largely sampling noise unless the same line is best/worst across nets.']
    DOC.write_text('\n'.join(L)+'\n',encoding='utf-8')
main()
