#!/usr/bin/env python3
"""Read-only evidence ledger: independent PGN replay/hash, no search execution."""
from pathlib import Path
import json, hashlib, collections, math
import chess, chess.pgn
R=Path('day25-expansion')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ck(v,s):
 if not v:raise ValueError(s)
def take(q,*keys,default=None):
 for k in keys:
  if k in q:return q[k]
 return default
# No selection after result: exact local file list from E-series inventory, candidate as recorded in PGN.
S=[
 ('E006-StrongSingular','search/REPORT.json','games.pgn','StrongSingular ON','fixed30k','archive'),
 ('E007-CaptureLMRSafe','capture-safe/research/REPORT.json','games.pgn','CaptureLMRSafe ON','fixed20k','archive'),
 ('E011-trend-CA','corr-trend/CA-REPORT.json','CA.pgn','C','fixed5k','archive; C-v-A correlated with C-v-B'),
 ('E011-trend-CB','corr-trend/CB-REPORT.json','CB.pgn','C','fixed5k','archive; C-v-B not exact original Gen13 control'),
 ('E012-CorrPawn','corr-pawn-direct/BA-REPORT.json','BA.pgn','B','fixed10k','paired independent E013 timed failed'),
 ('E013-CorrPawn','corr-pawn-timed/REPORT.json','BA.pgn','B','time3+0.03','timed confirmation failed'),
 ('E014-AdaptiveAspiration','aspiration-gen13/REPORT.json','actual.pgn','ON','fixed10k','archive'),
 ('E015-ProbCut','probcut-gen13/REPORT.json','actual.pgn','ON','fixed10k','weak; Claude Night14 deeper non-confirmation'),
 ('E017-HistCheck','histcheck-gen13/REPORT.json','actual.pgn','ON','fixed10k','archive'),
 ('E021-RFPSafeDiscount','rfp-safe-discount/REPORT.json','actual.pgn','ON','fixed10k','archive'),
 ('E022-ImprovingFallback','improving-fallback-gen13/REPORT.json','actual.pgn','ON','fixed10k','archive weak'),
 ('E023-LmrFrac','lmr-frac-gen13/REPORT.json','actual.pgn','ON','fixed10k','paired independent E024 timed failed'),
 ('E024-LmrFrac','lmr-frac-timed/REPORT.json','BA.pgn','B','time3+0.03','timed confirmation failed'),
 ('E040-ContHist4','cont4-gen13/REPORT.json','actual.pgn','ON','fixed10k','weak; Claude Night15 assigned'),
 ('E042-LowPlyHist','lowply-gen13/REPORT.json','actual.pgn','ON','fixed10k','archive; Claude Night15 assigned'),
 ('E050-teacher20k','fresh-pilot/RESEARCH-ONLY-TIME/SUMMARY.json','ACTUAL.pgn','E050-RESEARCH','time10+0.1','already time-tested; lower interval0, no confirmation')]
def games(path,candidate):
 out=[]
 with path.open() as f:
  while (g:=chess.pgn.read_game(f)) is not None:
   ck(not g.errors,'PGN parse')
   h=g.headers;cw=h['White']==candidate
   ck(cw!=(h['Black']==candidate),'candidate name '+str(h))
   score={'1-0':float(cw),'0-1':float(not cw),'1/2-1/2':.5,'*':None}[h['Result']]
   b=g.board();moves=[]
   for m in g.mainline_moves():
    ck(m in b.legal_moves,'illegal'); b.push(m);moves.append(m.uci())
   if score is not None and h.get('Termination','').lower() not in ('time','time_forfeit','time forfeit'):
    o=b.outcome(claim_draw=False)
    ck((o is not None and o.result()==h['Result'])or(score==.5 and (b.is_fifty_moves()or b.is_repetition(3) or (h.get('Termination')=='THREEFOLD_REPETITION' and b.can_claim_threefold_repetition()) or (h.get('Termination')=='FIFTY_MOVES' and b.can_claim_fifty_moves()))), 'unproven result '+str(h.get('Termination')))
   out.append((h['Round'].rsplit('.',1)[0],cw,tuple(moves),score))
 return out
def one(e,rel,pgn,cand,condition,decision):
 f=R/rel;q=json.load(f.open());p=f.parent/pgn
 ck(sha(p)==q['pgn_sha256'],'pgn SHA '+e);g=games(p,cand);groups=collections.defaultdict(list);paths=collections.defaultdict(list)
 for r in g:
  groups[r[0]].append(r);paths[r[2]].append(r[0])
 ck(all(len(rs)==2 and len({r[1] for r in rs})==2 for rs in groups.values()),'color pairs '+e)
 ng=take(q,'games','actual_games',default=q.get('raw',{}).get('games'));np=take(q,'pairs','actual_pairs',default=q.get('raw',{}).get('pairs'))
 wd=[sum(r[-1]==v for r in g)for v in (1,.5,0)];caps=sum(r[-1] is None for r in g)
 wdlc=q.get('wdlc',{}); expwd=take(q,'WDL',default=q.get('raw',{}).get('WDL',[wdlc.get(k) for k in ('1','0.5','0')])); expcap=take(q,'caps','censored',default=q.get('raw',{}).get('caps',wdlc.get('*'))); ck(len(g)==ng and len(groups)==np and wd==expwd and caps==expcap,'counts '+e)
 duplicate=set(i for ps in paths.values()if len(ps)>1 for i in ps)
 # actual exact panel file where present; variable length openings for E050. Both colors must replay same opening prefix.
 op=f.parent/'openings.tsv';panel_sha=take(q,'opening_sha256','panel_sha256')
 if op.exists() and panel_sha:
  ck(sha(op)==panel_sha,'panel SHA')
  rows=[tuple(line.rstrip('\n').split('\t')[-1].split())for line in op.open() if line.strip()]
  # opener schema may include header. Every 1-index pair maps to exact original row.
  if rows and rows[0][0] in ('moves','opening','moves_uci'):rows.pop(0)
  ck(len(rows)==np,'panel size '+e)
  for k,rs in groups.items():
   pref=rows[int(k)-1]
   ck(all(r[2][:len(pref)]==pref for r in rs),'pair opening '+e)
 else:
  ck(all(rs[0][2][:8]==rs[1][2][:8]for rs in groups.values()),'opening prefix '+e)
 elo=take(q,'candidate_elo_mid','elo_mid',default=q.get('raw',{}).get('elo_mid'))
 ci=take(q,'paired_bootstrap95','censor_pair_bootstrap95',default=q.get('raw',{}).get('elo_conservative95'))
 if 'paired_elo_equivalent_mid_and_conservative_interval' in q:elo,*ci=q['paired_elo_equivalent_mid_and_conservative_interval']
 return dict(id=e,report=rel,report_sha256=sha(f),pgn_sha256=sha(p),actual_games=len(g),actual_pairs=len(groups),WDL=wd,caps=caps,unique_paths=len(paths),duplicate_path_pairs=len(duplicate),candidate_elo_mid=elo,censor_paired_95=ci,condition=condition,decision=decision,raw_clock_time_verify=False,scope=q.get('scope'),strict_E050=q.get('strict'),raw_sha_validation='PGN + report + existing opening panel, legal replay, candidate color/outcome; not raw clock/complete historical global exclusion re-audit')
def main():
 ans=[]
 for entry in S:
  try:
   z=one(*entry);ans.append(z);print(json.dumps({'status':'PASS','result':z}),flush=True)
  except Exception as exc:
   print(json.dumps({'status':'FAIL','id':entry[0],'exception':str(exc)}),flush=True);raise
 print(json.dumps({'summary':{'reports':len(ans),'actual_games':sum(z['actual_games']for z in ans),'actual_pairs':sum(z['actual_pairs']for z in ans),'scope':'Counts audited, not pooled independent evidence across experiments. No games or engine execution.'}}))
if __name__=='__main__':main()
