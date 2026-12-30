"""Independent full-history legal claim/terminal/provenance verifier for prototype.
No external labels, no BTD writes. Natural eligible production traces only may be
passed to legacy game_rows exact packer; held/unresolved always return zero rows.
"""
import hashlib
import chess
from verify_night_selfplay import game_rows,require,phase,REC
POLICY='NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1'
def h(root,moves):return hashlib.sha256((root+'\n'+' '.join(moves)).encode()).hexdigest()
def verify(g,allow_fixture=False,scope="EVAL_ONLY_PROTOTYPE"):
 require(g['schema']=='RAM72_CLAIMSAFE_LEDGER_V2' and g['scope']==scope and g['policy']==POLICY,'unrecognized policy')
 require(not g['fixture'] or allow_fixture,'fixture forbidden in production')
 require(g['fixture'] or (g['initial_fen']==chess.STARTING_FEN and 8<=len(g['prefix'])<=20),'incomplete production history')
 b=chess.Board(g['initial_fen']);require(b.is_valid(),'invalid board');hist=[];events={e['ply']:e for e in g['claims']};require(len(events)==len(g['claims']),'duplicate claims')
 accepted=0;native_nodes=0
 for i,x in enumerate(g['prefix']+g['search']):
  prefix=i<len(g['prefix']);require(b.outcome(claim_draw=False) is None,'played after mandatory result')
  f=b.can_claim_fifty_moves();t=b.can_claim_threefold_repetition();e=events.pop(i,None)
  require(bool(e)==(f or t),'missing or spurious legal claim')
  if e:
   require(e['fen']==b.fen() and e['side']==('W' if b.turn else 'B') and e['history_sha']==h(g['initial_fen'],hist) and e['stage']==('PREFIX' if prefix else 'SEARCH') and e['decision']=='DEFER_TO_NATURAL','claim provenance mismatch')
   flags=e['witnesses'];require(set(flags)<={'FIFTY_CURRENT','FIFTY_PROSPECTIVE','THREEFOLD_CURRENT','THREEFOLD_PROSPECTIVE'},'unexpected witness')
   require(bool(set(flags)&{'FIFTY_CURRENT','FIFTY_PROSPECTIVE'})==f and bool(set(flags)&{'THREEFOLD_CURRENT','THREEFOLD_PROSPECTIVE'})==t,'rule witness coverage mismatch')
   for k,u in flags.items():
    if u is None:require(k.endswith('CURRENT') and (b.is_fifty_moves() if k.startswith('FIFTY') else b.is_repetition(3)),'invalid current claim')
    else:
     require(k.endswith('PROSPECTIVE'),'invalid move witness type');m=b.parse_uci(u);require(m in b.legal_moves,'illegal witness');b.push(m);require(b.is_fifty_moves() if k.startswith('FIFTY') else b.is_repetition(3),'invalid prospective witness');b.pop()
   if prefix:require(all(e[k] is None for k in ('completed_score','completed_depth','aligned','nodes')),'prefix cannot be searched label')
   else:require(e['completed_depth']==x['completed_depth'] and e['aligned']==x['aligned'] and e['nodes']==x['nodes'] and ((abs(e['completed_score'])>=31999 and x['cp'] is None) or e['completed_score']==x['cp']),'search provenance mismatch')
  u=x if prefix else x['uci'];m=b.parse_uci(u);require(m in b.legal_moves,'illegal game move')
  if not prefix:
   require(type(x['nodes']) is int and 0<x['nodes']<=g['budget']+max(64,g['budget']//100),'invalid nodes');native_nodes+=x['nodes']
   if x['sel']:
    require(x['aligned'] is True and x['completed_depth']>0 and type(x['cp']) is int and abs(x['cp'])<4000 and x['nodes']>=g['budget'],'unsupported label')
    require(not b.is_check() and not b.is_capture(m) and not m.promotion and b.halfmove_clock<80 and phase(b) in ('mid','end') and not x['protected_rejected'],'unsupported selection')
    accepted+=1
  b.push(m);hist.append(u)
 require(not events,'claim after final board/no recorded searched move')
 require(g['final_fen']==b.fen() and g['final_history_sha']==h(g['initial_fen'],hist) and native_nodes==g['native_nodes'] and accepted==g['raw_candidate_count'],'final receipt mismatch')
 o=b.outcome(claim_draw=False)
 if o is None:require(g['result'] is None and g['termination'] in ('DEADLINE','PLY_CAP') and g['eligibility']=='UNRESOLVED_REJECT','unresolved may not label');status='UNRESOLVED_REJECT'
 else:
  require(g['result']==o.result() and g['termination']==o.termination.name,'fabricated result')
  win=None if o.winner is None else ('W' if o.winner else 'B')
  status='HELD_AMBIGUOUS' if win and any(e['side']!=win for e in g['claims']) else 'NATURAL_ELIGIBLE'
  require(g['eligibility']==status,'invalid eligibility')
 require(g['admitted_candidate_count']==(accepted if status=='NATURAL_ELIGIBLE' else 0),'held/unresolved row leak')
 # Exact existing packer only for eligible production histories, no file write.
 if status=='NATURAL_ELIGIBLE' and not g['fixture']:
  x=game_rows(g);require(len(x[4])==accepted,'packer provenance mismatch')
 return {'status':status,'raw_candidates':accepted,'admitted_candidates':accepted if status=='NATURAL_ELIGIBLE' else 0,'result':g['result']}
