"""Independent python-chess claim verifier; no engine or training data mutation."""
import pathlib,json,collections,hashlib
import chess
from verify_night_selfplay import orbit,sha
r=pathlib.Path(__file__).parent
manifest=json.loads((r/'claim-pilot-manifest.json').read_text());m={x['seed']:x for x in manifest['seeds']};assert len(m)==28
games={};keys=set();stats=collections.defaultdict(collections.Counter);errors=[];plies=0
def check_event(b,e,history):
 assert e['fen']==b.fen() and e['side']==('W' if b.turn else 'B') and e['history_sha']==hashlib.sha256(' '.join(history).encode()).hexdigest()
 reason=e['reason'];move=e['move'];assert b.can_claim_draw()
 if reason=='FIFTY_CURRENT':assert move is None and b.is_fifty_moves()
 elif reason=='THREEFOLD_CURRENT':assert move is None and b.is_repetition(3)
 elif reason in ('FIFTY_PROSPECTIVE','THREEFOLD_PROSPECTIVE'):
  mv=b.parse_uci(move);assert mv in b.legal_moves;b.push(mv);assert b.is_fifty_moves() if reason.startswith('FIFTY') else b.is_repetition(3);keys.add(orbit(b));b.pop()
 else:assert False,reason
for line in (r/'claim-pilot-games.jsonl').open():
 g=json.loads(line);s=m[g['seed']];k=(g['seed'],g['mode']);assert k not in games and g['scope']=='EVAL_ONLY' and g['budget']==s['budget'] and g['stratum']==s['stratum']
 b=chess.Board();history=[];events={e['ply']:e for e in g['events']};assert len(events)==len(g['events'])
 keys.add(orbit(b))
 for ply,mv in enumerate(g['prefix']+[a['uci'] for a in g['moves']]):
  assert b.outcome(claim_draw=False) is None
  if ply in events:check_event(b,events[ply],history)
  elif b.can_claim_draw():errors.append({'seed':g['seed'],'mode':g['mode'],'ply':ply,'missing_claim_event':True})
  m_=b.parse_uci(mv);assert m_ in b.legal_moves;b.push(m_);history.append(mv);keys.add(orbit(b));plies+=1
 if g['termination']=='OWN_SCORE_LEGAL_CLAIM':
  assert g['mode']=='RATIONAL' and g['result']=='1/2-1/2' and b.outcome(claim_draw=False) is None
  e=g['claim'];assert e==events[len(history)] and e['depth']>0 and e['aligned'] and e['completed_score']<=0
  check_event(b,e,history);assert b.parse_uci(e['searched_move']) in b.legal_moves
 elif g['result'] is not None:
  o=b.outcome(claim_draw=False);assert o is not None and o.result()==g['result'] and g['claim'] is None
 else:assert g['termination'] in ('DEADLINE','PLY_CAP')
 winner=None if g['result'] in (None,'1/2-1/2') else ('W' if g['result']=='1-0' else 'B')
 hold=bool(winner is not None and any(e['side']!=winner for e in events.values()));assert hold==g['posthoc_hold']
 assert g['candidate_rows']==sum(a['sel'] for a in g['moves'])
 z=stats[g['mode']];z['games']+=1;z['nodes']+=g['nodes'];z['selected_candidates']+=g['candidate_rows'];z['decisive']+=winner is not None;z['draw']+=g['result']=='1/2-1/2';z['unresolved']+=g['result'] is None;z['claim_games']+=bool(events);z['claimed']+=g['claim'] is not None;z['hold']+=hold;z['held_candidate_rows']+=g['candidate_rows'] if hold else 0
 if g['mode']=='NO_CLAIM':z['original_outcome_reproduced']+=g['result']==g['original_result']
 games[k]=g
pairs=[];pstats=collections.Counter();strata=collections.defaultdict(collections.Counter)
for seed,s in manifest['seeds'] and m.items():
 if not all((seed,v) in games for v in ('NO_CLAIM','RATIONAL')):continue
 a,b=(games[(seed,v)] for v in ('NO_CLAIM','RATIONAL'));z=strata[s['stratum']];z['pairs']+=1
 common=min(len(a['moves']),len(b['moves']));equal=(a['prefix']==b['prefix'] and all(x['uci']==y['uci'] and x['cp']==y['cp'] and x['nodes']==y['nodes'] for x,y in zip(a['moves'][:common],b['moves'][:common])))
 pstats['pairs']+=1;pstats['identical_overlap_moves_scores_nodes']+=equal;z['identical_prefix']+=equal
 if not equal:pstats['differing_before_stop']+=1
 changed=a['result']!=b['result'];pstats['outcome_change']+=changed;z['outcome_change']+=changed
 if b['claim'] is not None:
  pstats['rational_claim']+=1;z['rational_claim']+=1
  if a['result'] in ('1-0','0-1'):
   winner='W' if a['result']=='1-0' else 'B';side=b['claim']['side'];pstats['claimant_base_winner']+=side==winner;pstats['claimant_base_loser']+=side!=winner;z['claimant_base_winner']+=side==winner;z['claimant_base_loser']+=side!=winner
  i=len(b['moves'])
  if i<len(a['moves']):
   x=a['moves'][i];e=b['claim'];pstats['claim_search_matches_base_move_score_nodes']+=(x['uci']==e['searched_move'] and x['cp']==e['completed_score'] and x['nodes']==e['nodes'])
  pstats['candidate_rows_removed_by_claim']+=a['candidate_rows']-b['candidate_rows']
 pairs.append({'seed':seed,'stratum':s['stratum'],'base_result':a['result'],'rational_result':b['result'],'identical_overlap':equal,'claim':b['claim'] is not None,'base_hold':a['posthoc_hold'],'base_candidates':a['candidate_rows'],'rational_candidates':b['candidate_rows']})
out=r/'claim-pilot-eval-only.hex';out.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
raw=r/'claim-pilot-pairs.json';raw.write_text(json.dumps(pairs,indent=2,sort_keys=True)+'\n')
report={'scope':'EVAL_ONLY; enriched nonrepresentative previously sampled seeds','status':'COMPLETE' if len(games)==56 and not errors else 'PARTIAL_OR_EVENT_PARITY_FAILURE','games':len(games),'legal_plies':plies,'manifest_sha':sha(r/'claim-pilot-manifest.json'),'ledger_sha':sha(r/'claim-pilot-games.jsonl'),'pairs_sha':sha(raw),'eval_keys':len(keys),'eval_keys_sha':sha(out),'by_mode':{k:dict(v) for k,v in stats.items()},'paired':dict(pstats),'strata':{k:dict(v) for k,v in strata.items()},'missed_claim_events':errors,'limitations':'Enriched seeds, not population rate; same-start replay may differ due search history. WDL actual outcome under declared policy; no training labels or automatic relabel.'}
(r/'claim-pilot-verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
