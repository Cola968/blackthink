"""Read-only screen of prior calibration PGN. No search/teacher labels/training."""
import collections,json,re,statistics
from pathlib import Path
import chess,chess.pgn,chess.syzygy
from verify_night_selfplay import sha,orbit
D=Path(__file__).parent.resolve();P=D.parent/'calibration-20261230.pgn'
assert sha(P)=='87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441'
oldkeys=set((D.parent/'calibration-eval-only.hex').read_text().splitlines())
tb=chess.syzygy.open_tablebase(str(D.parent.parent/'endgame/op3700-200/tb'))
VAL={1:1,2:3,3:3,4:5,5:9,6:0};PAT=re.compile(r'^([+-]?(?:\d+(?:\.\d+)?|M\d+))/(\d+)\s+([0-9.]+)s, n=(\d+)')
def cp(c):
 m=PAT.match(c)
 if not m:return None
 score=m[1];return dict(cp=(31999 if not score.startswith('-') else -31999) if 'M' in score else round(100*float(score)),depth=int(m[2]),seconds=float(m[3]),nodes=int(m[4]))
def material(b,c):
 return sum(VAL[p]*len(b.pieces(p,c)) for p in VAL)
def nonpawn(b):
 return sum(VAL[p]*(len(b.pieces(p,True))+len(b.pieces(p,False))) for p in (2,3,4,5))
def stage(b,ply):
 return 'early_30ply' if ply<=30 else 'low_material' if nonpawn(b)<=12 else 'queenless' if not b.queens else 'queen_present'
def passed_advanced(b,c):
 out=[]
 for sq in b.pieces(chess.PAWN,c):
  r=chess.square_rank(sq);f=chess.square_file(sq)
  if (r<4 if c else r>3):continue
  if any(abs(chess.square_file(z)-f)<=1 and (chess.square_rank(z)>r if c else chess.square_rank(z)<r) for z in b.pieces(chess.PAWN,not c)):continue
  out.append(chess.square_name(sq))
 return out
def regime(b,c):
 rs=[len(b.pieces(chess.ROOK,x)) for x in (c,not c)];qs=[len(b.pieces(chess.QUEEN,x)) for x in (c,not c)];ms=[sum(len(b.pieces(p,x)) for p in (2,3)) for x in (c,not c)]
 if sum(qs):return 'queen_present'
 if sum(rs) and not sum(ms):return 'pure_rook_pawn'
 if sum(rs) and sum(ms):return 'rook_minor_mix'
 if sum(ms):return 'minor_pawn'
 return 'pawn_only'
games=[];agg=collections.defaultdict(collections.Counter);examples=collections.defaultdict(list);missing=collections.Counter();tb_rows=[]
with P.open() as fd:
 idx=0
 while (g:=chess.pgn.read_game(fd)):
  idx+=1;h=g.headers;c=h['White']=='G3';opp=h['Black'] if c else h['White'];out='draw' if h['Result']=='1/2-1/2' else 'win' if (h['Result']=='1-0')==c else 'loss'
  z=agg[out];z['games']+=1;z['termination_'+h['Termination']]+=1
  b=g.board();hist=[];own=[];allturns=[];first_low=None;first_tb=None
  for i,node in enumerate(g.mainline()):
   assert node.move in b.legal_moves and orbit(b).hex() in oldkeys
   d=cp(node.comment)
   if i>=16 and d is None:missing['G3' if b.turn==c else 'other']+=1
   info=dict(ply=i,move=node.move.uci(),g3=b.turn==c,score=d,fen=b.fen(),key=orbit(b).hex(),g3_material=material(b,c)-material(b,not c),pieces=len(b.piece_map()),nonpawn=nonpawn(b),stage=stage(b,i),regime=regime(b,c),opp_advanced_passers=passed_advanced(b,not c),g3_advanced_passers=passed_advanced(b,c),check=b.is_check(),capture=b.is_capture(node.move),gives_check=b.gives_check(node.move),promotion=bool(node.move.promotion))
   if i>=16 and d is not None and b.turn==c:own.append(info)
   if first_low is None and nonpawn(b)<=12:first_low=info
   if len(b.piece_map())<=5:
    try:w=tb.probe_wdl(b)*(1 if b.turn==c else -1)
    except KeyError:w=None
    if w is not None:
     if first_tb is None:first_tb=(i,w)
     tb_rows.append(dict(idx=idx,ply=i,wdl_g3=w,fen=b.fen()))
   allturns.append(info);b.push(node.move);hist.append(node.move.uci())
  final=dict(fen=b.fen(),key=orbit(b).hex(),pieces=len(b.piece_map()),nonpawn=nonpawn(b),stage=stage(b,len(hist)),regime=regime(b,c),g3_material=material(b,c)-material(b,not c),opp_advanced_passers=passed_advanced(b,not c),g3_advanced_passers=passed_advanced(b,c))
  z['final_'+final['stage']]+=1;z['final_regime_'+final['regime']]+=1
  z['final_pieces_le10']+=final['pieces']<=10;z['final_pieces_le5']+=final['pieces']<=5;z['reached_low_material']+=first_low is not None;z['final_opp_advanced_passers']+=bool(final['opp_advanced_passers'])
  if first_tb:z['first_tb_'+str(first_tb[1])]+=1
  if own:
   tail=own[-1]['score']['cp'];z['last_g3_positive']+=tail>0;z['last_g3_negative']+=tail<0
  # first sustained <=-150, three consecutive G3 own completed comments.
  cross=next((j for j in range(len(own)-2) if all(x['score']['cp']<=-150 for x in own[j:j+3])),None)
  event=None
  if cross is not None:
   a=own[cross];z['sustained_minus150']+=1;z['onset_'+a['stage']]+=1;z['onset_regime_'+a['regime']]+=1
   if cross>0:
    prev=own[cross-1];delta=a['score']['cp']-prev['score']['cp'];path=allturns[prev['ply']:a['ply']]
    material_delta=a['g3_material']-prev['g3_material'];prevopp=allturns[prev['ply']-1] if prev['ply']>0 else None;reply=allturns[a['ply']-1];preopp=prevopp['score']['cp'] if prevopp and prevopp['score'] else None
    tags=[]
    if delta<=-100:tags.append('sharp_own_cp_drop')
    if material_delta<=-2:tags.append('material_loss_ge2')
    if any(x['capture'] or x['gives_check'] or x['promotion'] for x in path):tags.append('forcing_capture_check_promotion')
    if delta<=-100 and material_delta<=-2:tags.append('sharp_and_material')
    if delta<=-100 and material_delta>-2 and any(x['capture'] or x['gives_check'] or x['promotion'] for x in path):tags.append('sharp_forcing_no_material_loss')
    if delta<=-100 and material_delta>-2 and not any(x['capture'] or x['gives_check'] or x['promotion'] for x in path):tags.append('sharp_quiet_no_material_loss')
    if a['nonpawn']<=12 and material_delta>-2:tags.append('low_material_no_material_swing')
    if a['opp_advanced_passers']:tags.append('advanced_enemy_passer')
    if prev['score']['cp']>=-100 and preopp is not None and preopp>=200:tags.append('opponent_positive_before_own_threshold')
    for tag in tags:z[tag]+=1
    event=dict(idx=idx,round=h['Round'],opponent=opp,g3_color='W' if c else 'B',result=out,termination=h['Termination'],onset=a,prev=prev,delta=delta,material_delta=material_delta,opponent_before_cp=preopp,opponent_reply_cp=(reply['score']['cp'] if reply['score'] else None),reply=reply['move'],tags=tags,history_through_prev=hist[:prev['ply']],history_through_onset=hist[:a['ply']])
    for tag in tags:examples[tag].append(event)
  games.append(dict(idx=idx,round=h['Round'],opponent=opp,g3_color='W' if c else 'B',result=out,termination=h['Termination'],final=final,first_low=first_low,first_tb=first_tb,event=event))
tb.close()
# Counts/families only; select cases pre-search based on repeated independent opening/opponent and sharpness, no teacher labels.
summary={'pgn_sha256':sha(P),'scope':'EVAL_ONLY_READ_ONLY','games':len(games),'stats':{o:dict(z) for o,z in agg.items()},'comment_parse_missing':dict(missing),'tb_rows':len(tb_rows),'tb_games':len({x['idx'] for x in tb_rows}),'rules':'Own reported comments STM, threshold first <=-150 for 3 consecutive G3 turns; no causal proof. Final results pre-adjudicated; objective TB only on available <=5 boards; full playon missing.'}
(D/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');(D/'games.jsonl').write_text(''.join(json.dumps(x,separators=(',',':'))+'\n' for x in games));(D/'tb-eval-only.json').write_text(json.dumps(tb_rows,indent=2)+'\n')
print(json.dumps(summary,indent=2))
