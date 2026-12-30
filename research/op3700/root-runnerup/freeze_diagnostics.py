import json,hashlib,pathlib,chess,chess.pgn,collections
from verify_night_selfplay import orbit
D=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/calibration')
P=D/'calibration-20261230.pgn';M=D/'failure-screen-20261230/diagnostic-manifest.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(P)=='87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441'
assert sha(M)=='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
m=json.loads(M.read_text());prior=[r for k in ('passer_loss','passer_draw_control','queen_quiet_loss','queen_quiet_draw_control')for r in m[k]]
# All actual AG08 selected indices (including any backup prior root), and their full known prefixes.
exclude={r['idx']for r in prior};protected=set()
for r in prior:
 b=chess.Board();protected.add(orbit(b).hex())
 for u in r['history']:b.push_uci(u);protected.add(orbit(b).hex())
 protected.update((r['root_orbit'],r['onset_orbit']))
old=set((D/'calibration-eval-only.hex').read_text().splitlines())
rank=lambda *x:hashlib.sha256(('RAM72-ROOT-RUNNER-UP-20261230:'+':'.join(map(str,x))).encode()).hexdigest()
games=[];total=0
with P.open()as f:
 while (g:=chess.pgn.read_game(f)):
  total+=1;assert not g.errors
  if total in exclude:continue
  h=g.headers;a=h['White']=='G3';assert a!=(h['Black']=='G3')
  result=h['Result'];score=.5 if result=='1/2-1/2'else float((result=='1-0')==a)
  opp=h['Black']if a else h['White'];b=g.board();hist=[];cand=[[],[]]
  for ply,node in enumerate(g.mainline()):
   assert node.move in b.legal_moves
   if 18<=ply<=70 and b.turn==a and not b.is_check() and not b.is_game_over(claim_draw=False) and not b.can_claim_draw():
    legal=list(b.legal_moves);k=orbit(b).hex()
    if len(legal)>=12 and k in old and k not in protected and (18<=ply<=40 or 42<=ply<=70):
     tg=sum(b.is_capture(x)or b.gives_check(x)for x in legal)
     item=dict(idx=total,ply=ply,opponent=opp,round=h['Round'],reported_result=result,reported_termination=h['Termination'],g3_color='white'if a else 'black',source_outcome=score,fen=b.fen(),history=hist.copy(),actual_move=node.move.uci(),root_orbit=k,legal=len(legal),tactical_legal=tg,opening_16=hist[:16])
     cand[int(ply>=42)].append(item)
   hist.append(node.move.uci());b.push(node.move)
  if all(cand):games.append(dict(idx=total,score=score,opp=opp,opening=tuple(hist[:16]),candidates=cand))
assert total==512
selected=[];used_games=set();used_roots=set();used_openings=set()
def select(stratum,n,tactical=False):
 group=[];seen_opps=set()
 for phase in (0,1,2):
  for g in sorted(games,key=lambda x:rank(stratum,x['idx'])):
   if g['idx']in used_games or (stratum=='loss' and g['score']!=0)or(stratum!='loss'and g['score']==0):continue
   if phase==0 and (g['opp']in seen_opps or g['opening']in used_openings):continue
   if phase==1 and g['opening']in used_openings:continue
   rows=[]
   for candidates in g['candidates']:
    eligible=[r for r in candidates if r['root_orbit']not in used_roots and (not tactical or r['tactical_legal']>=3)]
    if not eligible:break
    rows.append(min(eligible,key=lambda r:rank(stratum,r['idx'],r['ply'])))
   if len(rows)!=2 or rows[0]['root_orbit']==rows[1]['root_orbit']:continue
   for r in rows:r['stratum']=stratum;selected.append(r);used_roots.add(r['root_orbit'])
   used_games.add(g['idx']);used_openings.add(g['opening']);seen_opps.add(g['opp']);group.append(g['idx'])
   if len(group)==n:return group
 raise RuntimeError((stratum,len(group),len(games)))
ids={s:select(s,8,s=='tactical_control')for s in ('loss','control','tactical_control')}
assert len(selected)==48 and len(used_games)==24 and not used_games&exclude and not used_roots&protected
manifest={'schema':'RAM72_ROOT_RUNNER_UP_DIAGNOSTIC_V1','scope':'EVAL_ONLY; no claim of objective loss or independent Elo; all source decisive games adjudicated','status':'FROZEN_READ_ONLY_NO_SEARCH','pgn_sha':sha(P),'excluded_manifest_sha':sha(M),'excluded_game_ids':sorted(exclude),'excluded_prefix_orbits_count':len(protected),'selection':'8 loss / 8 nonloss / 8 distinct nonloss tactical control games; fixed ply18–40,42–70 on G3 turn, legal>=12, no check/claim/terminal; tactical control >=3 captures or checks; SHA rank per game/ply, breadth opponents then openings then fill, no search score/label selection; selected roots disjoint from AG08 prefix/onset orbits; cluster by 16-ply opening, shared early histories possible','selected_ids':ids,'unique_openings':len(used_openings),'rows':selected}
data=json.dumps(manifest,separators=(',',':'),sort_keys=True)
print(hashlib.sha256((data+'\n').encode()).hexdigest());print(data)
