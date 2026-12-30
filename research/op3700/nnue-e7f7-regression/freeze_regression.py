"""Read-only freeze of previously generated exact G3 diagnostic and next NNUE protocol."""
import json,hashlib
from pathlib import Path
import chess
from verify_night_selfplay import sha,orbit
D=Path(__file__).parent.resolve();P=D.parent;N=P.parents[1];G=N.parent/'endgame/claimsafe-generator/games.jsonl';Q=N.parent/'endgame/deep-root-instability-20261230/run/queries.jsonl';R=N.parent/'endgame/deep-root-instability-20261230/run/receipt.json'
assert sha(G)=='4ebec942a64b335e22dc37c4868fc2126ecebe2521141d94a92c249a71a44a1b'
assert sha(Q)=='e24171538a6626f21f796e0855b3b0ff65721637ad7f51098e31dc43b3d636fd'
r=json.loads(R.read_text());assert r['ledger_sha']==sha(Q)
g=next(json.loads(l) for l in G.open() if json.loads(l)['game_id']==4200000003);hist=g['prefix']+[m['uci'] for m in g['search']];assert hist[153]=='e7f7'
rootkeys=set((P/'all-eval-only-orbits.hex').read_text().splitlines());positions=[]
b=chess.Board(g['initial_fen'])
for i,u in enumerate(hist[:155]):
 if i in (152,153,154):
  assert b.outcome(claim_draw=False) is None and orbit(b).hex() in rootkeys
  positions.append(dict(ply=i,fen=b.fen(),stm='W' if b.turn else 'B',actual_move=u,claim_available=b.can_claim_draw(),root_orbit=orbit(b).hex()))
 b.push_uci(u)
assert len(positions)==3
base=[];query_plan=[]
for line in Q.open():
 q=json.loads(line)
 if q['ply']==153 and q['mode']=='BASE':
  assert q['aligned'] and q['actual_nodes']==q['budget']
  base.append({k:q[k] for k in ('ply','mode','forced','budget','actual_nodes','cp_stm','white_cp','depth','completed','played','aligned','completed_pv')})
  query_plan.append({'ply':153,'budget':q['budget'],'force':q['forced']})
assert len(base)==6
t=json.loads((P/'transition-report.json').read_text());adj=[x for x in t['transition'] if x['ply'] in (152,153,154)]
# Additional forced e4c2 is predeclared diagnostic only if both baseline and candidate available;
# no new search now. Adjacent100k serves transition context, not independent outcome sample.
m=dict(schema='OP3700_NNUE_E7F7_REGRESSION_V1',scope='EVAL_ONLY_NO_TRAINING',source={'gid':g['game_id'],'seed':g['seed'],'actual_natural_result':g['result'],'original_search_ledger_sha256':sha(G),'deep_query_ledger_sha256':sha(Q),'deep_receipt_sha256':sha(R),'transition_report_sha256':sha(P/'transition-report.json')},history_root_fen=g['initial_fen'],history_moves_through_ply155=hist[:155],positions=positions,baseline={'engine_sha256':'2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa','network_sha256':'73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1','search_source_sha256':'8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f','queries':base,'adjacent_100k_context':adj},candidate={'engine_sha256':None,'network_sha256':None,'architecture_id':None,'search_source_sha256':None,'exporter_parity_receipt_sha256':None,'status':'WAIT_FOR_EXACT_OWNER_APPROVED_COMPATIBLE_ARTIFACTS'},protocol={'primary_queries':query_plan,'optional_symmetric_queries':[{'ply':153,'budget':n,'force':'e4c2'} for n in (500000,1000000)],'optional_adjacent_100k':[{'ply':i,'budget':100000,'force':'free'} for i in (152,154)],'threads':1,'hash_mb':64,'cold_each_query':True,'full_history':True,'score':'STM cp and White cp; Black root at153; require completed played/root-move alignment','actual_nodes':'exact budget required except explicitly reported mate/depth completion; no comparison if unsupported telemetry','comparison':'Identical search source/options and runtime where architecture supports both nets; if architecture differs use independently hash-pinned same-search compatible builds with verified own NNUE loading/export parity and OFF diagnostic options; otherwise report confounded/no causal NNUE conclusion','outcomes':'report free best, forced e7f7, e4c6, optional e4c2 at same budgets; distinguish free and forced search values (restricted search changes tree); PV legality, child board, cp sign, score delta, NPS separately; no theorem from own eval, no target training or promotion','new_evaluation_keys':'all observed legal PV trajectory and root keys must be added to EVAL_ONLY union; no reuse in training'})
(D/'manifest.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');print(sha(D/'manifest.json'),positions)
