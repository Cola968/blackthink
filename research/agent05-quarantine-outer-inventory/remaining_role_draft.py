import json,pathlib,collections,hashlib
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();delta=(D/'OUTER-ROLE-DELTA.json').read_bytes();m=json.loads(raw);d=json.loads(delta)
u={k:v for k,v in m['paths'].items()if v['proposed_role']=='REVIEW_REQUIRED'and k not in d['changes']};assert len(u)==157
rows={}
def role(k):
 n=pathlib.Path(k).name.lower();l=k.lower()
 if n.endswith('.pgn.gz'):return 'REPLAY_REQUIRED','recognized compressed PGN container; future actual content/legality proof required, no decompression now'
 if n.endswith('.gz'):return 'REVIEW_REQUIRED','compressed model, binary, code dependency, table or delta candidate; exact independent provenance must identify real contents; no filename-only nonpath designation'
 if '/bt-a-019/raw/'in l:return 'REPLAY_REQUIRED','AG07 actual bounded first-row schema contains embedded pgn field; all records require full legal replay'
 if k in ('day25-expansion/kbnk-root/RAW.json','day25-expansion/kbnk-root-history/RAW.json','day25-expansion/loss/run1/sample.json'):return 'REPLAY_REQUIRED','AG07 bounded JSON schema review includes moves/pgn; full histories available'
 if k in ('gen17-night/equalgame-parity-control.jsonl','gen17-night/equalgame-parity-teacher.jsonl','gen17-night/scout-parity-raw.jsonl','gen17-night/equalgame-parity-paths.json','gen17-night/realized-parity-raw.json','gen17-night/static-tech-fresh-20261225/games.json','gen17-night/teacher-compare-games.json'):return 'REPLAY_REQUIRED','AG07 actual bounded schema review showed game histories engine/index/moves or keyed driver lists; exact full paths required'
 if k in ('day25-expansion/endgame-dtm/RAW.json','day25-expansion/kbnk-dtm/RAW.json'):return 'REPLAY_REQUIRED','AG07 bounded schema FEN plus PV; preserve actual legal PV paths with nonstandard starts separately, not claim whole game'
 if k=='bt-feature-audit/dot-40k-candidate-01/games-manifest.jsonl':return 'ALIAS_PROOF_REQUIRED','AG07 bounded schema index/result/SHA with no full moves; link exact full raw histories or retain missing path gap'
 if k=='v412_work/stage02/exercism/game-of-life.json':return 'NON_CHESS_METADATA','AG07 bounded JSON schema cases/exercise, unrelated explicit provenance still required to exclude from Blackthink coverage'
 if k=='day25-expansion/loss-tactical/GAMES.jsonl':return 'SUPPORT_METADATA','AG07 bounded schema result/plies only; conditional exact link to actual game histories, not standalone proof'
 if n in ('receipt.json','stderr.log')and 'fresh-pilot/'in l:return 'SUPPORT_METADATA','AG07 reviewed worker receipt schemas and exact zero stderr stat; actual underlying raw path references and byte pins still required'
 if n in ('data-report.json','fresh-contract.json','path-overlap.json','technical-path-exclusion.json','technical-path-fixture-replay.json','equalgame-parity-receipt.json','equalgame-parity.json','realized-parity-receipt.json','reserve.json','previous-overlap.json','gen17-game-balance-diagnostic-v35-20261225.json','gen17-stratified-game-balance-diagnostic-v35-20261225.json','draw-cp-comparison.json'):return 'SUPPORT_METADATA','proposed typed report/contract/result or prior exclusion proof; actual independent schema and exact underlying data/unknown linkage required, no path clearance'
 # FEN/EPD/position tables, label telemetry ID/idx, opening plans, state-history prefixes.
 if any(v in n for v in ('fen','position','opening','sample','raw','gradient')):return 'PREFIX_PROOF_REQUIRED','AG07 bounded schema group FEN/position/prefix/label ID or idx; require exact immutable source inputs and all available history/PV linkage; unknown full histories retained'
 return 'REVIEW_REQUIRED','no substantive exact role decision yet'
for k,v in sorted(u.items()):
 r,e=role(k);rows[k]=dict(previous_role='REVIEW_REQUIRED',proposed_role=r,reason=e,bytes=v['bytes'],actual_hash_verified=False,actual_path_replayed=False)
counts=dict(collections.Counter(v['proposed_role']for v in rows.values()))
out=dict(schema='AG05_OUTER_REMAINING_ROLE_REVIEW_DRAFT_V1',source_run=m['source_run'],base_metadata_sha256=sha(raw),role_delta_sha256=sha(delta),coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,actual_hash_verified=False,actual_path_replayed=False,remaining_review_count=counts.get('REVIEW_REQUIRED',0),counts=counts,paths=rows)
(D/'REMAINING-157-ROLE-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),counts)
print('remaining unexpected',[k for k,v in rows.items()if v['proposed_role']=='REVIEW_REQUIRED'and not k.endswith('.gz')])

