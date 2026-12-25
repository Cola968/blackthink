import json,pathlib,hashlib,collections,re
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'ADDITIONAL-PREFIX-LINK-CANDIDATES.json').read_bytes();assert sha(raw)=='9fd114b526ac58ba70b0b1c4a8a94c5725834741049bb90dcb7d298db615af8e';a=json.loads(raw)
ind=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(ind)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';b=json.loads(ind);assert b['all_8869_independent_hashes_verified']is True and b['all_prior_coverage_complete']is False;known={x['path']for x in b['files']}
candidates={x['path']:x for x in a['files']}
# Additional directly linked files explicitly named by existing static producer code, not recursive discovery.
direct=[]
for n in ('CONFIRM.json','DEEP.jsonl','SHALLOW.jsonl'):direct.append('day25-expansion/corr-timed-loss-audit/'+n)
for n in ('state-aliasing','state-history-pilot','state-history-deep'):
 for f in ('DETAILS.json','SELECTION.json','SOURCE-PROVENANCE.json','STATIC.tsv'):
  if (R/'day25-expansion'/n/f).is_file():direct.append('day25-expansion/'+n+'/'+f)
for i in range(6):
 for budget in (2500,20000):
  f=f'day25-expansion/fresh-pilot/lworker{i}/RECEIPT-{budget}.json'
  if (R/f).is_file():direct.append(f)
for f in sorted((R/'day25-expansion/nnue-layer-attribution').glob('*-actual.tsv')):direct.append(str(f.relative_to(R)))
for k in direct:
 if k in known or k in candidates:continue
 st=(R/k).stat();candidates[k]=dict(path=k,bytes=st.st_size,mtime_ns=st.st_mtime_ns,proposed_role='PREFIX_PROOF_REQUIRED',actual_sha256=None,reason='direct linked path/label output or receipt named by exact extant static producer script')
# Code evidence pins are small static source metadata, not data. Actual path read/legality remains later.
code_groups={
 'day25-expansion/true20k-scale':('day25-expansion/true20k-scale/produce_v2.py','day25-expansion/true20k-scale/produce.py'),
 'day25-expansion/state-replacement-small':('day25-expansion/state-replacement-small/select_panel.py','day25-expansion/state-replacement-small/launch.py'),
 'day25-expansion/state-history-pilot':('day25-expansion/state-history-pilot/select.py','day25-expansion/state-history-pilot/analyze.py'),
 'day25-expansion/state-history-deep':('day25-expansion/state-history-deep/analyze.py','day25-expansion/state-history-pilot/select.py'),
 'day25-expansion/state-aliasing':('day25-expansion/state-aliasing/select_pairs.py','day25-expansion/state-aliasing/analyze.py'),
 'day25-expansion/fresh-pilot':('day25-expansion/fresh-pilot/produce.py',),
 'day25-expansion/nnue-layer-attribution':('day25-expansion/nnue-layer-attribution/attribute.py',),
 'day25-expansion/corr-timed-loss-audit':('day25-expansion/corr-timed-loss-audit/analyze.py',),
 'gen17-kpk-diagnostic-20261225':('gen17-kpk-diagnostic-20261225/audit.py','gen17-kpk-diagnostic-20261225/balanced.py'),
 'gen17-teacher-strategy-confirm-20261225':('gen17-teacher-strategy-confirm-20261225/confirm.py','gen17-teacher-strategy-confirm-20261225/verify.py'),
 'gen17-teacher-strategy-20261225':('gen17-teacher-strategy-20261225/run.py','gen17-teacher-strategy-20261225/verify.py'),
 'gen17-night/GEN17-DEEP-TEACHER-10K-QUARANTINE':('gen17-teacher-strategy-20261225/run.py','gen17-teacher-strategy-confirm-20261225/confirm.py','day25-expansion/state-history-pilot/select.py'),
 'gen17-night/GEN17-DEEP-STAGED-10K-QUARANTINE':('gen17-teacher-strategy-20261225/run.py','gen17-teacher-strategy-confirm-20261225/confirm.py','day25-expansion/state-history-pilot/select.py'),
}
def src_refs(k):
 for pref,srcs in code_groups.items():
  if k.startswith(pref+'/'):
   return [dict(path=z,sha256=sha((R/z).read_bytes()),bytes=(R/z).stat().st_size)for z in srcs if (R/z).is_file()]
 return []
def model_doc(k):
 n=pathlib.Path(k).name
 return k.startswith(('day25-expansion/agent01-nnue/','day25-expansion/anchored-fresh/','day25-expansion/current-wide-v3/','day25-expansion/fresh-pilot/','day25-expansion/fresh80k/','day25-expansion/agent05-v3-normal-admitted/')) and ('MATCHED' in n or n=='H512-INPUT-GATE.json')and n.endswith('.json')and not n.endswith('.jsonl')
# Explicit schema review of small model/lease/aggregate docs only; no raw path rows inspected.
def keys_of(x,depth=0):
 if depth>16:return {'DEPTH_LIMIT'}
 if isinstance(x,dict):return set(x)|set().union(*(keys_of(v,depth+1)for v in x.values()))
 if isinstance(x,list):return set().union(*(keys_of(v,depth+1)for v in x)) if x else set()
 return set()
raw_key_names={'fen','true_fen','raw_fen','pgn','moves','moves_uci','history_moves','game_moves','opening_moves','positions','rows','frozen_rows','game_paths'}
files=[];metadata_review={}
for k,v in sorted(candidates.items()):
 f=R/k;st=f.lstat();assert f.resolve()==f and f.is_file()and not f.is_symlink()and st.st_size==v['bytes']and st.st_mtime_ns==v['mtime_ns']
 n=f.name.lower();srefs=src_refs(k)
 if model_doc(k)and st.st_size<=131072:
  content=f.read_bytes();doc=json.loads(content);ks=keys_of(doc)
  # Exclude only typed nonpath metadata with no actual row/move/FEN/PGN schema.
  if not(ks&raw_key_names):
   metadata_review[k]=dict(path=k,bytes=st.st_size,sha256=sha(content),top_level_keys=sorted(doc)if isinstance(doc,dict)else[],recursive_key_count=len(ks),schema_reason='small model training/export lease/result aggregate, no explicit FEN/moves/PGN/row schema; retain byte inventory, independent metadata review still required',proposed_role='REVIEW_REQUIRED',actual_independent_role_reviewed=False)
 is_meta=n.endswith(('-receipt.json','receipt.json','selection.json','source-provenance.json','-gate.json'))or n.startswith('cohort-shard-')or n in ('frozen-population.json','frozen-allocations.json','frozen-index.json','confirm.json')
 role='REVIEW_REQUIRED'if model_doc(k)or not srefs else('SUPPORT_METADATA'if is_meta else'PREFIX_PROOF_REQUIRED')
 if n in ('frozen.jsonl','frozen-cohort.jsonl','panel.tsv','input.txt','true20k-quarantine.jsonl','train_candidate-true20k-quarantine.jsonl','devval-true20k-quarantine.jsonl')and srefs:role='PREFIX_PROOF_REQUIRED'
 files.append(dict(path=k,bytes=st.st_size,mtime_ns=st.st_mtime_ns,dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,ctime_ns=st.st_ctime_ns,expected_sha256=metadata_review[k]['sha256']if k in metadata_review else None,sha_origin='actual_small_typed_model_metadata_expected'if k in metadata_review else None,proposed_role=role,static_producer_evidence=srefs,source_relation='explicit path-bearing input/frozen/panel/fixture/cohort/quarantine/label or directly linked support under known research root; actual content schema/alias/legality remains pending'))
assert not(set(known)&{z['path']for z in files}) and set(candidates)=={z['path']for z in files}
plan=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=b['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B4_ADDITIONAL_PREFIX_LINKS',base_metadata_sha256=b['metadata_sha256'],original_8869_composition_sha256=sha(ind),original_8869_files_sha256=b['files_sha256'],additional_metadata_discovery_sha256=sha(raw),scope='one bounded direct omitted prefix/input/panel/cohort/fixture and supporting metadata addendum; original 8869 immutable; no legal path or alias coverage inferred',additional_candidates=len(candidates),retained_small_metadata_review_candidates=metadata_review,files=files,file_count=len(files),bytes=sum(z['bytes']for z in files),previous_pin_count=sum(z['expected_sha256']is not None for z in files),ordered_path_list_sha256=sha(canon([z['path']for z in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_prior_coverage_complete=False)
(D/'HASH-B4-PLAN.json').write_bytes(canon(plan));print(sha(canon(plan)),len(canon(plan)),plan['file_count'],plan['bytes'],len(metadata_review),plan['ordered_path_list_sha256'],collections.Counter(z['proposed_role']for z in files),sum(bool(z['static_producer_evidence'])for z in files))

