import json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();assert sha(raw)=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';old=json.loads(raw);rows={z['path']:z for z in old['files']}
p_raw=(D/'HASH-B4-PLAN.json').read_bytes();p=json.loads(p_raw);u=[z for z in p['files']if z['proposed_role']=='REVIEW_REQUIRED'];assert len(u)==97
def ev(k,rel):
 z=rows[k];return dict(path=k,sha256=z['sha256'],bytes=z['bytes'],relation=rel)
def code(k):f=R/k;b=f.read_bytes();return dict(path=k,sha256=sha(b),bytes=len(b),relation='TYPED_SCHEMA_EVIDENCE')
def schema(x):
 d=collections.defaultdict(set)
 def visit(q):
  if isinstance(q,dict):
   for k,v in q.items():d[k].add(type(v).__name__);visit(v)
  elif isinstance(q,list):
   for v in q:visit(v)
 visit(x);return {k:sorted(v)for k,v in sorted(d.items())}
static_map={
 'day25-expansion/agent05-v3-full40k/': ['day25-expansion/agent07-v3-verify/verify_full40k.py'],
 'day25-expansion/agent05-v3-compare-40000/':['day25-expansion/agent07-v3-verify/verify_teacher40.py'],
 'day25-expansion/state-feature-contract/':['day25-expansion/state-feature-contract/analyze.py'],
 'day25-expansion/nnue/':['day25-expansion/nnue/offset_audit.py','day25-expansion/nnue/transfer_audit.py'],
 'day25-expansion/nnue-channel-audit/':['day25-expansion/nnue-channel-audit/audit.py'],
 'day25-expansion/ag08-wrong-bishop-fortress/':['day25-expansion/ag08-wrong-bishop-fortress/fixtures.py'],
 'day25-expansion/kbnk-root-history/':['day25-expansion/kbnk-root-history/fresh_proof.py'],
 'bt-feature-audit/nmp-oracle/':['bt-feature-audit/nmp-oracle/generate.py','bt-feature-audit/nmp-oracle/validate.py'],
 'compute-coordinator-20261225/BT-A-004/':['compute-coordinator-20261225/BT-A-004/weights.py','compute-coordinator-20261225/BT-A-004/summarize.py'],
 'gen17-recovery/':['gen17-recovery/selfplay_gen17.py','gen17-recovery/partial_filter.py'],
 'gen17-night/GEN17-DEEP-DEVVAL-REFERENCE-1250-TECHNICAL/':['gen17-teacher-strategy-confirm-20261225/verify.py','gen17-teacher-strategy-20261225/run.py'],
}
proofs={};gaps={};counts=collections.Counter();refs_match=0
for z in u:
 k=z['path'];f=R/k;v=rows[k];evidence=[ev(k,'TYPED_SCHEMA_EVIDENCE')];unknown=[];summary={};n=f.name
 if n.startswith('COHORT-shard-')or n=='GEN17-COHORT-1148-TECHNICAL.json':
  data=f.read_bytes();assert sha(data)==v['sha256'];q=json.loads(data);summary=schema(q);role='SUPPORT_METADATA';reason='typed source cohort metadata exact raw/games/producer_report/rows file SHA references; not moves or FEN records'
  for ref in q['raw']+[q['games'],q['producer_report'],q['rows']]:
   rel=str(pathlib.PurePosixPath(k).parent/ref['file']);old_ref=rows.get(rel)
   if old_ref and old_ref['sha256']==ref['sha256']:
    evidence.append(ev(rel,'UNDERLYING_PATH_ARTIFACT'));refs_match+=1
   elif old_ref:
    unknown.append('actual independent digest mismatch '+rel);gaps[rel]=dict(path=rel,expected_sha256=ref['sha256'],actual_sha256=old_ref['sha256'],status='DIGEST_MISMATCH')
   else:
    g=R/rel;entry=dict(path=rel,expected_sha256=ref['sha256'],actual_sha256=None,status='EXTANT_UNHASHED'if g.is_file()else'UNAVAILABLE',bytes=g.stat().st_size if g.is_file()else None)
    if g.is_file()and '/retained.jsonl'in rel:
     orig='gen17-night/'+str(pathlib.PurePosixPath(rel).parent.name)+'/retained.jsonl';o=rows.get(orig)
     if o and o['sha256']==ref['sha256']:entry['original_retained_digest_matches_expected']=ev(orig,'PREFIX_SOURCE_ARTIFACT');evidence.append(ev(orig,'PREFIX_SOURCE_ARTIFACT'))
    gaps[rel]=entry;unknown.append(entry['status']+' '+rel+' expected '+ref['sha256'])
 elif f.suffix=='.json'and v['bytes']<131072 and n not in ('FRESH-PANEL.json','FROZEN-INDEX.json'):
  data=f.read_bytes();assert sha(data)==v['sha256'];q=json.loads(data);summary=schema(q)
  # Model/lease/result docs: only typed aggregate scalar positions; no actual raw FEN/moves/PGN/hash-index data.
  suspicious={a for a in summary if a.lower() in ('fen','true_fen','pgn','moves','moves_uci','history_moves','game_moves','opening_moves')or a=='positions'and summary[a]!=['int']}
  if suspicious:role='REVIEW_REQUIRED';reason='metadata schema contains path/position-bearing keys requiring exact independent classification';unknown.append('nonpath role not assumed')
  else:
   role='SUPPORT_METADATA';reason='typed model/export/train lease, result or gate aggregate schema, scalar position counts only; no exact FEN/moves/PGN/history fields in metadata'
   # Match metadata-declared SHA references against actual independently hashed known refs, no guessed linkage.
   hashes=set()
   def collect(q):
    if isinstance(q,dict):
     for a,w in q.items():
      if isinstance(w,str)and len(w)==64 and all(t in '0123456789abcdef'for t in w):hashes.add(w)
      else:collect(w)
    elif isinstance(q,list):
     for w in q:collect(w)
   collect(q)
   linked=[a for a,w in rows.items()if w['sha256']in hashes and a!=k]
   for a in sorted(set(linked)):evidence.append(ev(a,'SCOPE_SUPPORT_ARTIFACT'))
   if not linked:unknown.append('exact underlying data/reference/pack metadata linkage not independently matched; aggregate is not history proof')
 else:
  code_refs=[]
  for prefix,srcs in static_map.items():
   if k.startswith(prefix):
    code_refs=[code(a)for a in srcs if (R/a).is_file()];break
  if code_refs:
   evidence+=code_refs;role='PREFIX_PROOF_REQUIRED';reason='exact existing source/verifier code confirms fixture/panel, frozen/matched or sampled position/label identity input; all available history/PV linkage must later be independently checked, no raw legal replay'
   summary=dict(static_producer_paths=[a['path']for a in code_refs],source_artifact_name=n)
   unknown.append('exact full history/prefix/position identity legality and linked raw correspondence pending')
  else:role='REVIEW_REQUIRED';reason='no substantive static producer or typed metadata evidence yet';unknown.append('schema classification unresolved')
 proofs[k]=dict(schema='AG05_B4_ROLE_PROOF_DRAFT_V1',agent='AG05',source_run=old['source_run'],path=k,actual_file_sha256=v['sha256'],actual_file_bytes=v['bytes'],proposed_role='REVIEW_REQUIRED',conditional_final_role=role,reason=reason,schema_summary=summary,evidence=evidence,unknown_path_gaps=unknown,independent_role_review_pending=True,actual_legal_history_replayed=False,global_historical_clearance=False)
 counts[role]+=1
out=dict(schema='AG05_B4_REVIEW_97_ROLE_DRAFT_V1',source_run=old['source_run'],status='CONDITIONAL_ROLE_PROOFS_EXACT_BYTES_ADDITIONAL_DIRECT_LINK_GAPS_RETAINED',integrated_b1_b5_sha256=sha(raw),b4_plan_sha256=sha(p_raw),proof_count=len(proofs),role_counts=dict(counts),cohort_explicit_ref_matches=refs_match,cohort_explicit_ref_gaps=gaps,proofs=proofs,independent_role_review_pending=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'B4-REVIEW-97-ROLE-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),dict(counts),refs_match,len(gaps),collections.Counter(x['status']for x in gaps.values()),sum(x['bytes']or 0 for x in gaps.values()))

