import json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory')
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();old=json.loads(raw);m=json.loads((D/'OUTER-METADATA-DRAFT.json').read_bytes());d=json.loads((D/'B4-REVIEW-97-ROLE-DRAFT.json').read_bytes());p=d['proofs']
groups=collections.defaultdict(list);aliases=collections.defaultdict(list)
for z in old['files']:
 role=p.get(z['path'],{}).get('conditional_final_role',z['proposed_role']);groups[(z['scope'],role)].append({k:z[k]for k in ('path','sha256','bytes')})
 if z['scope']=='ARCHIVES':aliases[(z['sha256'],z['bytes'])].append(z['path'])
zipmeta=m['zip_central_directory_metadata'];ag=[];zc=ze=zb=zo=0
for (h,n),paths in sorted(aliases.items()):
 paths=sorted(paths);iszip=paths[0]in zipmeta
 if iszip:
  refs=[zipmeta[k]for k in paths];assert len({x['candidate_member_metadata_sha256']for x in refs})==1
  z=refs[0];zc+=z['candidate_member_count'];ze+=z['entries'];zb+=sum(x[1]for x in z['candidate_members']);zo+=1
 ag.append(dict(sha256=h,bytes=n,paths=paths,representative=paths[0],format='ZIP'if iszip else'NON_ZIP_ARCHIVE',exact_container_digest_equality=True,member_alias_or_role_proof_complete=False))
assert len(ag)==542 and zo==496 and ze==11884 and zc==8574 and zb==3143287664
scope_rows=[]
for (scope,role),rs in sorted(groups.items()):
 scope_rows.append(dict(scope=scope,proposed_role=role,count=len(rs),bytes=sum(z['bytes']for z in rs),ordered_refs_sha256=sha(canon(rs)),all_legal_replay_or_role_proof_complete=False))
out=dict(schema='AG05_STREAMING_SCOPE_PROOF_PLAN_DRAFT_V1',source_run=old['source_run'],status='DRAFT_NO_REPLAY_OR_ARCHIVE_LEASE',integrated_b1_b5_sha256=sha(raw),b4_role_97_draft_sha256=sha((D/'B4-REVIEW-97-ROLE-DRAFT.json').read_bytes()),scope_role_groups=scope_rows,archive_container_refs=1019,archive_total_bytes=2861350578,exact_container_digest_groups=542,duplicate_container_ref_count=477,unique_container_bytes=sum(x['bytes']for x in ag),unique_zip_groups=496,unique_zip_compressed_bytes=sum(x['bytes']for x in ag if x['format']=='ZIP'),unique_zip_entries=ze,unique_zip_candidate_members=zc,unique_zip_candidate_declared_uncompressed_bytes=zb,nonzip_archive_groups=46,nonzip_compressed_bytes=sum(x['bytes']for x in ag if x['format']!='ZIP'),archive_digest_groups=ag,all_archive_members_reviewed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'STREAMING-SCOPE-PROOF-PLAN-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['unique_container_bytes'],out['unique_zip_compressed_bytes'],out['nonzip_compressed_bytes'])

