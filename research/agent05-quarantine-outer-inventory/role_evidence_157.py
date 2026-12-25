import json,pathlib,collections,hashlib
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(raw)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';old=json.loads(raw)
draft=(D/'REMAINING-157-ROLE-DRAFT.json').read_bytes();rd=json.loads(draft);comp=(D/'COMPRESSED-40-B3-PRODUCER-COMPARISON.json').read_bytes();cc=json.loads(comp)
b4p=(D/'E109-B4-ACTUAL.json').read_bytes();b4i=(D/'E109-B4-AG07-ACTUAL.json').read_bytes();assert sha(b4p)=='c6e7bc6e011007531ece0e22607f23d1487adc621ba27d73a2f2b6691569168a'and sha(b4i)=='8ace7c1f5734fd3899bb056a59df266787e825a658a293747be6f4da298b6980'
bp=json.loads(b4p);bi=json.loads(b4i);assert bi['independent_exact_file_digest_equality']is True and bi['producer_receipt_sha256']==sha(b4p)and bi['files_sha256']==bp['files_sha256'] and bp['files_sha256']==sha(canon(bp['files']))
rows={z['path']:z for z in old['files']};assert not set(rows)&{z['path']for z in bp['files']};rows.update({z['path']:z for z in bp['files']})
b5=json.loads((D/'HASH-B5-PLAN.json').read_bytes())
# Exact actual byte refs; "candidate linkage" is never represented as proven identity equality.
def ev(k,relation):
 z=rows[k];return dict(path=k,sha256=z['sha256'],bytes=z['bytes'],relation=relation)
def same_dir(k,names):
 p=pathlib.PurePosixPath(k).parent;return [str(p/n)for n in names if str(p/n)in rows]
def prefix_paths(k):
 n=pathlib.PurePosixPath(k).name;parent=str(pathlib.PurePosixPath(k).parent);o=[]
 if '/lworker'in k:return same_dir(k,['INPUT.txt','RECEIPT-2500.json','RECEIPT-20000.json'])
 if '/state-replacement-small/worker'in k:return same_dir(k,['PANEL.tsv'])+[z for z in ['day25-expansion/state-replacement-small/FROZEN.jsonl','day25-expansion/state-replacement-small/TRUE20K-QUARANTINE.jsonl']if z in rows]
 if '/state-history-deep/'in k:return same_dir(k,['PANEL.tsv','DETAILS.json'])+[z for z in ['day25-expansion/state-history-pilot/FROZEN.jsonl','day25-expansion/state-history-pilot/PANEL.tsv']if z in rows]
 if '/state-history-pilot/'in k or '/state-aliasing/'in k:return same_dir(k,['FROZEN.jsonl','PANEL.tsv','DETAILS.json','STATIC-FENS.tsv','TRUE20K-QUARANTINE.jsonl'])
 if '/nnue-layer-attribution/'in k:return same_dir(k,['FIXTURES.tsv'])+[z for z in rows if z.startswith(parent+'/')and z.endswith('-actual.tsv')]
 if '/nnue-output-gradient/'in k:return [z for z in rows if z.endswith('/FROZEN-COHORT.jsonl')and ('GEN17-DEEP-'in z or z.startswith('gen17-teacher-strategy'))]
 if '/corr-timed-loss-audit/'in k:return same_dir(k,['DEEP.jsonl','SHALLOW.jsonl','CONFIRM.json'])
 if k.startswith('gen17-kpk-diagnostic-20261225/'):
  return same_dir(k,['FROZEN-COHORT.jsonl','SYNTHETIC-COHORT.jsonl','ORACLE-TECHNICAL-ROWS.jsonl','SYNTHETIC-ORACLE-TECHNICAL-ROWS.jsonl','SYNTHETIC-FENS.txt'])
 if 'GEN17-DEEP-'in k:return same_dir(k,['FROZEN-COHORT.jsonl','FROZEN-INDEX.json','MATCHED-QUARANTINE.jsonl'])
 if '/static-tech-fresh-20261225/'in k:return same_dir(k,['games.json','full-path-keys.txt','full-path-digests.u64'])
 if k.startswith('gen17-night/teacher-compare'):return [z for z in ['gen17-night/teacher-compare-games.json','gen17-night/teacher-compare-tech-keys.txt']if z in rows]
 if '/loss/run1/'in k:return same_dir(k,['sample.json'])
 if 'WIDTH-OPENINGS-PLAN' in n or 'NEW-DEVVAL-Q3-FENS' in n:return [z for z in rows if z.startswith(parent+'/')and (z.endswith('.pgn')or z.endswith('openings.tsv'))]
 return o
def support_paths(k):
 if k.startswith('compute-coordinator-20261225/BT-B-002/'):return same_dir(k,['games.pgn','played-paths.u64','openings.tsv'])
 if '/fresh-pilot/gworker' in k:return same_dir(k,['RAW.jsonl','INPUT.txt'])
 if '/fresh-pilot/dev-reference/worker' in k:return same_dir(k,['RAW.tsv','INPUT.txt'])
 if k in ('day25-expansion/fresh-pilot/DATA-REPORT.json','day25-expansion/fresh-pilot/FRESH-CONTRACT.json'):
  return same_dir(k,['JOBS.jsonl','COMPLETE-GAMES.jsonl','FROZEN-ROWS.jsonl','OPENINGS-PLAN.json'])+[z for z in rows if z.startswith('day25-expansion/fresh-pilot/gworker')and z.endswith('/RAW.jsonl')]
 if k.startswith('day25-expansion/loss-tactical/'):return same_dir(k,['GAMES.pgn','openings.tsv'])
 if k.startswith('gen17-kpk-diagnostic-20261225/'):return same_dir(k,['FROZEN-COHORT.jsonl','SYNTHETIC-COHORT.jsonl','RAW-40000.jsonl','RAW-160000.jsonl','RAW-400000.jsonl'])
 if '/static-tech-fresh-20261225/' in k:return same_dir(k,['games.json','fens.json','full-path-digests.u64','full-path-keys.txt'])
 if 'equalgame-parity' in k:return [z for z in ['gen17-night/equalgame-parity-control.jsonl','gen17-night/equalgame-parity-teacher.jsonl','gen17-night/equalgame-parity-paths.json']if z in rows]
 if 'realized-parity' in k:return [z for z in ['gen17-night/realized-parity-raw.json','gen17-night/realized-parity-tech-keys.txt']if z in rows]
 if '/agent05-v3/TECHNICAL-'in k:return [z for z in rows if z.startswith('gen17-night/static-tech-fresh-20261225/')and not z.endswith('/RESERVE.json')]
 return []
proofs={}
for k,x in sorted(rd['paths'].items()):
 if k in cc['proofs']:
  v=dict(cc['proofs'][k]);v['independent_B3_verification_pending']=False;v['independent_role_review_pending']=True # AG07 substantive review result needs distinct exact receipt
  v['actual_B3_independent_receipt_sha256']='4887a2888732fb176ab2c028d1a86e4eb92f4178d461dc5776f0fc25468f9b65';proofs[k]=v;continue
 z=rows[k];role=x['proposed_role'];linked=[];unknown=[]
 if role=='REPLAY_REQUIRED':evidence=[ev(k,'UNDERLYING_PATH_ARTIFACT')]
 elif role=='PREFIX_PROOF_REQUIRED':
  linked=prefix_paths(k);evidence=[ev(k,'TYPED_SCHEMA_EVIDENCE')]+[ev(p,'PREFIX_SOURCE_ARTIFACT')for p in sorted(set(linked)-{k})]
  if not linked:unknown.append('Exact original full path/input identity linkage beyond this actual position/prefix file not established; must retain identity exclusion and missing suffix unknown.')
 elif role=='SUPPORT_METADATA':
  linked=support_paths(k);evidence=[ev(k,'TYPED_SCHEMA_EVIDENCE')]+[ev(p,'UNDERLYING_PATH_ARTIFACT')for p in sorted(set(linked)-{k})]
  if not linked:unknown.append('Exact underlying report source raw path references not independently proven yet; no history omission allowed.')
 elif role=='ALIAS_PROOF_REQUIRED':
  evidence=[ev(k,'TYPED_SCHEMA_EVIDENCE')];unknown.append('Exact per-game raw digest/index correspondence pending B5 independent hash and actual full legal replay; no alias/dedupe permission.')
 elif role=='NON_CHESS_METADATA':
  evidence=[ev(k,'TYPED_SCHEMA_EVIDENCE')]
 else:raise ValueError((k,role))
 # Same folder/static relation is only proposed evidence; independent schema and ID equality must be verified before an AG07 final proof.
 proofs[k]=dict(schema='AG05_ROLE_PROOF_DRAFT_V1',agent='AG05',source_run=old['source_run'],path=k,actual_file_sha256=z['sha256'],actual_file_bytes=z['bytes'],proposed_role='REVIEW_REQUIRED',conditional_final_role=role,reason=x['reason'],schema_summary=x['reason'],evidence=evidence,unknown_path_gaps=unknown,underlying_linkage_candidate_paths=sorted(set(linked)-{k}),identity_or_legal_replay_verified=False,independent_role_review_pending=True,global_historical_clearance=False)
 if role=='ALIAS_PROOF_REQUIRED':proofs[k]['b5_pending_raw_paths']=[z['path']for z in b5['files']if z['scope_directory']=='bt-feature-audit/dot-40k-candidate-01/games']
assert len(proofs)==157
doc=dict(schema='AG05_OUTER_157_ROLE_EVIDENCE_DRAFT_V1',source_run=old['source_run'],status='ALL_157_EXACT_BYTE_ROLE_PROPOSALS_ONLY_INDEPENDENT_ROLE_AND_LINKAGE_PENDING',frozen_8869_composition_sha256=sha(raw),b4_producer_receipt_sha256=sha(b4p),b4_independent_receipt_sha256=sha(b4i),remaining_role_draft_sha256=sha(draft),compressed_producer_comparison_sha256=sha(comp),role_counts=dict(collections.Counter(v['conditional_final_role']for v in proofs.values())),proof_count=len(proofs),explicit_unknown_path_gaps_count=sum(bool(v.get('unknown_path_gaps'))for v in proofs.values()),all_independent_roles_reviewed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,proofs=proofs)
(D/'OUTER-157-ROLE-EVIDENCE-DRAFT.json').write_bytes(canon(doc));print(sha(canon(doc)),len(canon(doc)),doc['role_counts'],doc['explicit_unknown_path_gaps_count'])
groups={}
for role in sorted({z['proposed_role']for z in old['files']}):
 z=[{k:x[k]for k in ('path','sha256','bytes')}for x in old['files']if x['proposed_role']==role]
 groups[role]=dict(count=len(z),bytes=sum(x['bytes']for x in z),ordered_digest_sha256=sha(canon(z)),paths_sha256=sha(canon([x['path']for x in z])))
g=dict(schema='AG05_FROZEN_8869_ROLE_GROUPS_V1',source_run=old['source_run'],composition_sha256=sha(raw),group_roles_proposed_not_independently_reviewed=True,groups=groups,all_prior_coverage_complete=False,global_historical_clearance=False)
(D/'FROZEN-8869-ROLE-GROUPS.json').write_bytes(canon(g));print('groups',sha(canon(g)),groups)

