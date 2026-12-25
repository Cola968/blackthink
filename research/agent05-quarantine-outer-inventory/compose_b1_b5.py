import json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(raw)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';old=json.loads(raw);assert old['all_8869_independent_hashes_verified']is True and old['actual_file_count']==8869
rows={z['path']:z for z in old['files']};bindings=dict(old['bindings'])
for name,planname,ps,is_,n,b,prior,new in [('E109-B4','HASH-B4-PLAN.json','c6e7bc6e011007531ece0e22607f23d1487adc621ba27d73a2f2b6691569168a','8ace7c1f5734fd3899bb056a59df266787e825a658a293747be6f4da298b6980',261,380134854,13,248),('E110-B5','HASH-B5-PLAN.json','1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10','339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2',2384,20143653,2096,288)]:
 pb=(D/(name+'-ACTUAL.json')).read_bytes();ib=(D/(name+'-AG07-ACTUAL.json')).read_bytes();assert sha(pb)==ps and sha(ib)==is_ and (D/(name+'-EXIT.txt')).read_text().strip()=='0'and (D/(name+'-AG07-EXIT.txt')).read_text().strip()=='0'
 p=json.loads(pb);i=json.loads(ib);assert i['producer_receipt_sha256']==ps and i['independent_exact_file_digest_equality']is True and i['files_sha256']==p['files_sha256']==sha(canon(p['files'])) and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
 assert (i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,prior,new)
 planraw=(D/planname).read_bytes();assert sha(planraw)==p['bindings']['hash_batch_plan_sha256'];plan=json.loads(planraw);refs={z['path']:z for z in plan['files']};assert len(refs)==n and set(refs)=={z['path']for z in p['files']}
 for z in p['files']:
  rel=z['path'];v=refs[rel];assert rel not in rows and z['bytes']==v['bytes']and (v['expected_sha256']is None or z['sha256']==v['expected_sha256'])
  rows[rel]=dict(path=rel,sha256=z['sha256'],bytes=z['bytes'],batch=name,independent_exact_file_digest_equality=True,proposed_role=v['proposed_role'],role_draft_source=planname,scope=v.get('scope_directory','B4_ADDITIONAL_LINKAGE'),actual_independent_role_reviewed=False)
 bindings[name]=dict(producer_receipt_sha256=ps,independent_receipt_sha256=is_,actual_file_count=n,actual_bytes_hashed=b,files_sha256=p['files_sha256'],old_pins=prior,new_pins=new)
assert len(rows)==11514 and sum(z['bytes']for z in rows.values())==6953067876
ordered=[rows[k]for k in sorted(rows)];groups={}
for role in sorted({z['proposed_role']for z in ordered}):
 rs=[{k:z[k]for k in ('path','sha256','bytes')}for z in ordered if z['proposed_role']==role]
 groups[role]=dict(count=len(rs),bytes=sum(z['bytes']for z in rs),ordered_digest_sha256=sha(canon(rs)),paths_sha256=sha(canon([z['path']for z in rs])))
stats=(D/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json').read_bytes();alias=(D/'EARLY-GAME-MANIFEST-ALIAS-LINK-DRAFT.json').read_bytes();b6=(D/'HASH-B6-PLAN.json').read_bytes();role=(D/'OUTER-157-ROLE-EVIDENCE-DRAFT.json').read_bytes()
assert sha(stats)=='5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f'and sha(alias)=='8ed9392a349db19607638c6fd85ece458a543b4ccec096fca1c6b3177b6f617e'and sha(b6)=='e9fb1836384aeab9a99ec58267a1bcad1c3ed8a4076794ddcb2f39af42a53f65'
out=dict(schema='AG05_OUTER_B1_B5_INTEGRATED_HASH_ROLE_LEDGER_V1',source_run=old['source_run'],status='B1_B5_EXACT_INDEPENDENT_BYTE_EQUALITY_ROLE_REPLAY_AND_B6_PENDING',frozen_original_8869_composition_sha256=sha(raw),bindings=bindings,actual_independent_byte_verified_count=len(ordered),actual_independent_byte_verified_bytes=sum(z['bytes']for z in ordered),all_scoped_b1_b5_byte_digests_independently_verified=True,ordered_path_list_sha256=sha(canon(sorted(rows))),files_sha256=sha(canon(ordered)),proposed_role_groups=groups,companion_stats_support_draft_sha256=sha(stats),companion_stats_count=2384,companion_stats_bytes=657525,companion_stats_independent_role_review_pending=True,early_game_manifest_alias_link_draft_sha256=sha(alias),roles_157_evidence_draft_sha256=sha(role),minimal_b6_plan_sha256=sha(b6),minimal_b6_refs_pending=11,all_independent_roles_reviewed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,files=ordered)
(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['files_sha256'],{k:v['count']for k,v in groups.items()})

