#!/usr/bin/env python3
"""Metadata-only immutable GEN17 report class/cohort plan. No raw history/worker/member reads."""
import collections,hashlib,json,pathlib
P=pathlib.Path;D=P('day25-expansion/agent05-quarantine-outer-inventory');OUT=P(__file__).parent/'GEN17-HOMOGENEOUS-COHORT-PLAN.json'
sha=lambda b:hashlib.sha256(b).hexdigest();canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
PIN={'OUTER-B1-B5-INTEGRATED-LEDGER.json':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','REPORT-BACKED-ZIP-ROLE-COMPONENT.json':'53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6','E114-ZIP-BATCH2-ACTUAL.json':'ea4cf517b00e4f624cfbdc46946eb4c17b0ff81e7c9c906a446a9d2f637f848c','E114-ZIP-BATCH2-AG07-ACTUAL.json':'7472a9615059b4faa0003ab52eaa96d1b3583a5f4299105b3e77671a1e76005e'}
E120={'E120-GEN17-ACTUAL.json':'19839c9e8492cd874ed38c249b886472c32d2aee5e8204ecbb8397cd56f6a729','E120-AG07-ACTUAL.json':'0cf84254e1c23a5ab167296bbbe9d8e83a0867b1b92dc2907e15da47f44d046e'}
def get(path,h):
 b=path.read_bytes();assert sha(b)==h;return json.loads(b)
def descriptor(q):return dict(producer_sha256=q['producer_sha256'],engine_source_sha256=q['engine_source_sha256'],engine_sha256=q['engine_sha256'],network_sha256=q['network_sha256'],config=q['config'],production_method=q.get('production_method'),random_plies_balanced=q.get('random_plies_balanced'),balanced_start_rule=q.get('balanced_start_rule'))
def main():
 docs={k:get(D/k,v)for k,v in PIN.items()};old=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];assert old['all_scoped_b1_b5_byte_digests_independently_verified'] is True and old['files_sha256']==sha(canon(old['files']));refs={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in old['files']};role=docs['REPORT-BACKED-ZIP-ROLE-COMPONENT.json'];assert role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']));groups=collections.defaultdict(list);report_docs={};descs={}
 for n,x in refs.items():
  if not(n.startswith('gen17-night/shard-')and n.endswith('/REPORT.json')):continue
  q=get(P(n),x['sha256']);d=descriptor(q);k=sha(canon(d));descs[k]=d;report_docs[n]=q;groups[k].append(dict(report_ref=x,seed_start=q['seeds'][0],seed_end_inclusive=q['seeds'][1],attempts=q['games_attempted'],complete=q['valid_complete_games'],workers=q['workers'],retained=q['eligible_local_candidates']))
 # Engine binary identity is also pinned: if it subdivides any schema class, fail rather than merge.
 classes=[dict(class_sha256=k,descriptor=descs[k],reports=sorted(v,key=lambda a:a['seed_start']),shards=len(v),attempts=sum(a['attempts']for a in v),complete=sum(a['complete']for a in v),workers=sum(a['workers']for a in v))for k,v in sorted(groups.items(),key=lambda z:min(a['seed_start']for a in z[1]))]
 assert sum(c['shards']for c in classes)==432 and sum(c['attempts']for c in classes)==528440 and sum(c['complete']for c in classes)==184819 and sum(c['workers']for c in classes)==3174
 first=classes[0];assert first['shards']==3 and first['attempts']==1440 and first['reports'][0]['seed_start']==244501000 and [x['seed_start']for x in first['reports'][1:]]==[244501480,244501960]
 p=docs['E114-ZIP-BATCH2-ACTUAL.json'];i=docs['E114-ZIP-BATCH2-AG07-ACTUAL.json'];assert i['bindings']['producer_receipt_sha256']==PIN['E114-ZIP-BATCH2-ACTUAL.json'] and i['exact_member_row_equality']is True and p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups']))
 todo=[]
 for x in first['reports'][1:]:
  base=x['report_ref']['path'].removesuffix('/REPORT.json');q=report_docs[x['report_ref']['path']];g=next(z for z in p['groups']if z['scope_id']==P(base).name);rg=next(z for z in role['proved_groups']if z['container_sha256']==g['container_sha256']);ali={z['expected_ref']['path']:z['expected_ref']for z in g['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};local={n:v for n,v in refs.items()if n.startswith(base+'/')};assert ali==local and len(local)==x['workers']+5 and g['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(g['member_rows']))
  todo.append({**x,'directory':base,'files':[local[n]for n in sorted(local)],'file_refs_sha256':sha(canon([local[n]for n in sorted(local)])),'container_sha256':g['container_sha256'],'container_paths':g['all_container_path_refs_retained'],'member_rows_sha256':g['member_rows_sha256'],'expected_excluded':q['counts'].get('excluded_historical_AB',0)+q['counts'].get('excluded_canonical_duplicate_prior_or_current',0)})
 assert [(x['workers'],x['attempts'],x['complete'],x['retained'],x['expected_excluded'])for x in todo]==[(6,480,480,8698,41),(8,480,479,8913,51)]
 e= P('day25-expansion/agent04-gen17-representative-proof');ep=get(e/'E120-GEN17-ACTUAL.json',E120['E120-GEN17-ACTUAL.json']);ei=get(e/'E120-AG07-ACTUAL.json',E120['E120-AG07-ACTUAL.json']);assert ei['producer_receipt_sha256']==E120['E120-GEN17-ACTUAL.json'] and ep['raw_game_ledger_sha256']==ei['raw_game_ledger_sha256'] and ep['complete_game_ledger_sha256']==ei['complete_game_ledger_sha256'] and all((e/n).read_text().strip()=='0'for n in ('E120-GEN17-EXIT.txt','E120-AG07-EXIT.txt'))
 out=dict(schema='AG04_GEN17_HOMOGENEOUS_COHORT_PLAN_V1',scope='GEN17_OLD_BIASED_CLASS_REMAINING_TWO_SHARDS',source_run='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225',status='METADATA_ONLY_DRAFT',prior_pins=PIN,first_actual_proof_pins=E120,classes=classes,classes_sha256=sha(canon(classes)),selected_class_sha256=first['class_sha256'],selected_shards=todo,selected_shards_sha256=sha(canon(todo)),selected_attempts=960,selected_complete=959,selected_workers=14,selected_retained=17611,selected_excluded=92,raw_body_reads=0,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 with OUT.open('xb')as f:f.write(canon(out))
 print(sha(canon(out)),len(canon(out)),len(classes),len(todo),sum(sum(x['bytes']for x in q['files'])for q in todo))
if __name__=='__main__':main()
