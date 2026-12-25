import argparse,json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
a=argparse.ArgumentParser();a.add_argument('--b7-independent-sha',required=True);args=a.parse_args()
raw=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();assert sha(raw)=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';old=json.loads(raw);assert old['actual_independent_byte_verified_count']==11514 and old['all_scoped_b1_b5_byte_digests_independently_verified']is True
orig=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(orig)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';o=json.loads(orig);assert o['actual_file_count']==8869 and o['all_8869_independent_hashes_verified']is True
original={z['path']:z for z in o['files']};rows={z['path']:z for z in old['files'] if z['path']not in original};assert len(rows)==2645
bindings={k:v for k,v in old['bindings'].items()if k in ('E109-B4','E110-B5')}
for name,planname,ps,is_,n,b,prior,new in [('E111-B6','HASH-B6-PLAN.json','8c2174047c884e5a256d2e5524ea6c53634a0e5048389731feda18589231637a','d8493695c7089282edd386aa1ed86bad614e07d41415796eebb16799c9ab54ab',11,13009340,11,0),('E112-B7','HASH-B7-PLAN.json','232095b9cdddaea6adf80c4fb3bc34fc94023aad1b6d73987620dfa097a7fcef',args.b7_independent_sha,37,132272191,37,0)]:
 pb=(D/(name+'-ACTUAL.json')).read_bytes();ind_name=name+'-AG07-RETRY2' if name=='E112-B7'else name+'-AG07';ib=(D/(ind_name+'-ACTUAL.json')).read_bytes();assert sha(pb)==ps and sha(ib)==is_ and (D/(name+'-EXIT.txt')).read_text().strip()=='0'and (D/(ind_name+'-EXIT.txt')).read_text().strip()=='0'
 p=json.loads(pb);i=json.loads(ib);assert i['producer_receipt_sha256']==ps and i['independent_exact_file_digest_equality']is True and i['files_sha256']==p['files_sha256']==sha(canon(p['files'])) and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
 assert (i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,prior,new)
 planraw=(D/planname).read_bytes();assert sha(planraw)==p['bindings']['hash_batch_plan_sha256'];plan=json.loads(planraw);refs={z['path']:z for z in plan['files']};assert len(refs)==n and set(refs)=={z['path']for z in p['files']}
 for z in p['files']:
  rel=z['path'];v=refs[rel];assert rel not in rows and rel not in original and z['bytes']==v['bytes']and z['sha256']==v['expected_sha256']
  rows[rel]=dict(path=rel,sha256=z['sha256'],bytes=z['bytes'],batch=name,independent_exact_file_digest_equality=True,proposed_role=v['proposed_role'],role_draft_source=planname,scope='B6_EARLY_SAMPLE_LINKAGE'if name=='E111-B6'else'B7_DIRECT_COHORT_LINKAGE',actual_independent_role_reviewed=False)
 bindings[name]=dict(producer_receipt_sha256=ps,independent_receipt_sha256=is_,actual_file_count=n,actual_bytes_hashed=b,files_sha256=p['files_sha256'],old_pins=prior,new_pins=new)
stats=(D/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json').read_bytes();sr=(D/'E110-TELEMETRY-AG07-RETRY-ACTUAL.json').read_bytes();assert sha(stats)=='5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f' and sha(sr)=='c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915'
s=json.loads(stats);i=json.loads(sr)
# Exact independent receipt file digest pin above; compare ledger relation before introducing support roles.
assert s['files_sha256']==sha(canon(s['files']))=='49e5c7e158b2bb76b796669b794aa12550a5c2bbaf890ef9b3b44d6c52a404fb'
assert i['schema']=='AG07_B5_COMPANION_TELEMETRY_INDEPENDENT_SUPPORT_V1' and i['draft_sha256']==sha(stats) and i['stats_files_sha256']==s['files_sha256'] and i['stats_files']==2384 and i['actual_stats_bytes_read']==657525 and i['all_stats_byte_sha_equal']is True and i['all_raw_game_digest_links_exact']is True and i['no_raw_move_fen_pgn_history_fields']is True and i['actual_legal_history_replayed']is False and i['global_historical_clearance']is False
for z in s['files']:
 rel=z['path'];assert rel not in original and rel not in rows and z['game_raw_path']in rows and rows[z['game_raw_path']]['sha256']==z['game_raw_sha256']
 rows[rel]=dict(path=rel,sha256=z['sha256'],bytes=z['bytes'],batch='E110-TELEMETRY',independent_exact_file_digest_equality=True,proposed_role='SUPPORT_METADATA',role_draft_source='B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json',scope='B5_NUMBERED_RAW_COMPANION_TELEMETRY',actual_independent_role_reviewed=True)
assert len(rows)==5077 and len(rows)+len(original)==13946 and sum(z['bytes']for z in rows.values())+sum(z['bytes']for z in original.values())==7099006932
alias=(D/'E110-EARLY-MANIFEST-AG07-ACTUAL.json').read_bytes();assert sha(alias)=='733e0aae16f71477aee962be839b5d917ab96066047060a26a2a5a21851cb46f';al=json.loads(alias);assert al['schema']=='AG07_EARLY_GAME_MANIFEST_INDEPENDENT_ALIAS_LINK_V1' and al['manifest_rows']==1999 and al['all_manifest_game_stats_digest_index_equal']is True and al['absent_fallback_raw_index']==1938 and al['absent_fallback_raw_retained']is True and al['no_alias_dedupe_authorized']is True and al['actual_legal_history_replayed']is False and al['global_historical_clearance']is False
role157=(D/'OUTER-157-ROLE-EVIDENCE-DRAFT.json').read_bytes();r157=json.loads(role157);assert sha(role157)=='a4c74cc146a592156a4268d9a526d8da5cbb4678498c8809efd42f56ef40c039'and r157['explicit_unknown_path_gaps_count']==17
role97=(D/'B4-REVIEW-97-ROLE-DRAFT.json').read_bytes();assert sha(role97)=='d754be485c12a0a02bf1ba5a746d3db4bc674a65c72bcc582b4b64c7ac18a8f5'
rp=json.loads(role97)
# Preserve original B4 plan role even when a conditional AG05 role draft is available: independent proof still mandatory.
for rel,z in rows.items():
 if rel in rp['proofs']:z['conditional_role_draft']=rp['proofs'][rel]['conditional_final_role'];z['role_draft_sha256']=sha(role97)
ordered=[rows[k]for k in sorted(rows)]
out=dict(schema='AG05_OUTER_ADDITIVE_MANDATORY_LEDGER_V1',source_run=old['source_run'],status='INDEPENDENT_SCOPED_BYTE_EQUALITY_ROLE_AND_LEGAL_HISTORY_BLOCK',original_8869_composition_sha256=sha(orig),original_8869_files_sha256=o['files_sha256'],b1_b5_integrated_ledger_sha256=sha(raw),addendum_bindings=bindings,telemetry_support_draft_sha256=sha(stats),telemetry_independent_receipt_sha256=sha(sr),early_manifest_independent_receipt_sha256=sha(alias),roles_157_evidence_draft_sha256=sha(role157),roles_157_explicit_gap_count=17,roles_97_evidence_draft_sha256=sha(role97),addendum_count=len(rows),addendum_bytes=sum(z['bytes']for z in ordered),addendum_ordered_paths_sha256=sha(canon(sorted(rows))),addendum_files_sha256=sha(canon(ordered)),all_original_plus_addenda_count=len(rows)+len(original),all_original_plus_addenda_bytes=sum(z['bytes']for z in rows.values())+sum(z['bytes']for z in original.values()),all_scoped_byte_digests_independently_verified=True,all_scoped_roles_independently_reviewed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,files=ordered)
(D/'OUTER-ADDITIVE-MANDATORY-LEDGER.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['addendum_ordered_paths_sha256'],out['addendum_files_sha256'],out['addendum_count'],out['addendum_bytes'])

