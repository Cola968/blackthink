"""Read-only deduplicated preregistration, no engine searches."""
import json,hashlib
from pathlib import Path
import chess
from verify_night_selfplay import sha,orbit
D=Path(__file__).parent.resolve();P=D.parent;N=P.parent.parent
M=P/'diagnostic-manifest.json';assert sha(M)=='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
m=json.loads(M.read_text());old=set((P.parent/'calibration-eval-only.hex').read_text().splitlines())
A=N/'root-runnerup-20261230/manifest.json';ag=json.loads(A.read_text());agkeys=set((A.parent/'eval-only-orbits.hex').read_text().splitlines());agids=set(ag['selected_ids'])
cases=[];keys=set();seen=set();duplicates=[]
for fam in ('queen_quiet_loss','queen_quiet_draw_control'):
 for c in m[fam]:
  if c['root_orbit'] in seen:
   duplicates.append(dict(idx=c['idx'],root_orbit=c['root_orbit'],matched_case=next(x['idx'] for x in cases if x['root_orbit']==c['root_orbit']),reason='same root orbit / history-correlated; not an independent control'));continue
  seen.add(c['root_orbit']);b=chess.Board();path=set()
  for u in c['history']:
   assert b.outcome(claim_draw=False) is None;path.add(orbit(b).hex());b.push_uci(u)
  assert b.fen()==c['root_fen'] and orbit(b).hex()==c['root_orbit'];path.add(orbit(b).hex())
  actual=b.parse_uci(c['actual_g3_move']);assert actual in b.legal_moves;b.push(actual);child=b.fen();childkey=orbit(b).hex();path.add(childkey)
  reply=b.parse_uci(c['actual_opponent_reply']);assert reply in b.legal_moves;b.push(reply);assert b.fen()==c['onset_fen'];path.add(orbit(b).hex())
  assert path<=old and c['idx'] not in agids
  cases.append(dict(**c,family=fam,child_after_actual_fen=child,child_after_actual_orbit=childkey,calibration_full_path_keys=len(path),root_overlap_AG03=c['root_orbit'] in agkeys,child_overlap_AG03=childkey in agkeys,onset_overlap_AG03=c['onset_orbit'] in agkeys))
  keys|=path
assert len(cases)==9 and len(duplicates)==1
result=dict(schema='RAM72_QUIET_THREAT_SEE_DIAGNOSTIC_V1',scope='EVAL_ONLY',status='PREREGISTERED_WAIT_ROOT_REVIEW',source_manifest_sha=sha(M),source_pgn_sha=m['pgn_sha'],ag03_manifest_sha=sha(A),ag03_selected_game_overlap=0,ag03_exact_root_overlap=sum(c['root_overlap_AG03'] for c in cases),ag03_exact_child_overlap=sum(c['child_overlap_AG03'] for c in cases),ag03_exact_onset_overlap=sum(c['onset_overlap_AG03'] for c in cases),claude_81_overlap='UNVERIFIED: no accessible 81 game-ID/root-key ledger in cloud or inspected claude/op3700-search docs/tools; require exact IDs/keys to certify; no query before root review',architecture='No architecture changes, same own H768 G3-E04 network; test final isolated SEE vs exact same-build baseline, distinct from broad pruning or threat-feature training; not target training',binary={'BASE':'51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f','SEE_FINAL':'2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a','network':'73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'},cases=cases,excluded_duplicates=duplicates,plan={'root':'200k/1M unrestricted and forced historical own move, both arms; report actual selected alternatives and completed/played score alignment','after_own_move':'opponent to move, 200k unrestricted and forced historical reply, both arms; convert to G3 POV and report SEE/forcing indicators','after_actual_reply':'G3 to move, free200k both arms; optional static own NNUE/classical on each exact board identical net, not label oracle','expected_queries':126,'max_native_nodes':54_000_000,'cold_each_query':True,'threads':1,'hash_mb':64,'fixed_stm_and_g3_perspective':True,'timeout_seconds':240,'guard':'No execution before explicit root review. Never tune on these EVAL_ONLY positions. All observed PV orbits protected before training; no timed game match, no broad ablation.'},limits='Outcome-conditioned loss/control set, only one distinct draw control; all loss results adjudicated. No formal independent statistical effect; root move restriction changes tree. Exact legal historical move and subsequent reply are known, historical PV/abort alignment missing. Own net static/search scores not objective correctness; threat architecture work remains Opus.')
(D/'manifest.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');(D/'known-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keys)));print('manifest',sha(D/'manifest.json'),'keys',len(keys),sha(D/'known-eval-only.hex'),'AG03 overlap roots/child/onset',result['ag03_exact_root_overlap'],result['ag03_exact_child_overlap'],result['ag03_exact_onset_overlap'])
