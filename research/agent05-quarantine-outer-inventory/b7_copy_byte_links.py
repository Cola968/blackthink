import json,pathlib,hashlib
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory')
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'HASH-B7-PLAN.json').read_bytes();assert sha(raw)=='b65a02aa31ac919f4ea2153483debf3e079f46f0c7d8783ca288c6625ddd855c';p=json.loads(raw)
pr=(D/'E112-B7-ACTUAL.json').read_bytes();ir=(D/'E112-B7-AG07-RETRY2-ACTUAL.json').read_bytes();assert sha(pr)=='232095b9cdddaea6adf80c4fb3bc34fc94023aad1b6d73987620dfa097a7fcef'and sha(ir)=='8cf13950b9b4fe26d364119ccb4e4c53b77cadc8cfbde56e86d05fabc04e8df7'
b=json.loads(pr);i=json.loads(ir);assert i['independent_exact_file_digest_equality']is True and i['producer_receipt_sha256']==sha(pr)and i['files_sha256']==b['files_sha256']==sha(canon(b['files']))and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
rows={z['path']:z for z in b['files']};assert len(rows)==37
proof=[]
for x in p['files']:
 z=rows[x['path']];assert z['sha256']==x['expected_sha256']and z['bytes']==x['bytes']
 alias=x['original_verified_expected_alias']
 if alias:assert alias['sha256']==z['sha256']and alias['bytes']==z['bytes']
 proof.append(dict(path=x['path'],sha256=z['sha256'],bytes=z['bytes'],cohort_metadata_refs=x['cohort_metadata_refs'],original_verified_sample_copy_alias=alias,proposed_role='PREFIX_PROOF_REQUIRED'if alias else'SUPPORT_METADATA',actual_independent_byte_identity_verified=True,actual_original_sample_identity_rows_replayed=False,no_alias_dedupe_authorized=True))
assert sum(z['original_verified_sample_copy_alias']is not None for z in proof)==36
out=dict(schema='AG05_B7_DIRECT_COHORT_COPY_BYTE_LINK_PROOF_V1',source_run=p['source_run'],status='EXACT_INDEPENDENT_BYTE_COPY_LINKS_ROLE_AND_PREFIX_REVIEW_PENDING',b7_plan_sha256=sha(raw),b7_producer_receipt_sha256=sha(pr),b7_independent_retry2_receipt_sha256=sha(ir),all_37_expected_cohort_digest_matches=True,retained_copy_source_sha_size_exact_matches=36,recovery_support_metadata_refs=1,actual_prefix_identity_replayed=False,all_original_and_copy_paths_retained=True,no_alias_dedupe_authorized=True,global_historical_clearance=False,all_prior_coverage_complete=False,refs=proof,refs_sha256=sha(canon(proof)))
(D/'B7-DIRECT-COPY-BYTE-LINK-PROOF.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)))

