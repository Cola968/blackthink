#!/usr/bin/env python3
"""Metadata-only largest exact-source realized-scout chunk, no historical raw reads."""
import collections,hashlib,json,pathlib
P=pathlib.Path;D=P('day25-expansion/agent05-quarantine-outer-inventory');OUT=P(__file__).parent/'GEN17-REALIZED-FIRST4-PLAN.json'
sha=lambda b:hashlib.sha256(b).hexdigest();canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
CLASS_PLAN='4c0d6fcba6fa9655447b32d6dbe7417a7152c3bee3b00189176e0c9375ebe9a4';PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';ROLE='53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6'
def load(p,pin):b=p.read_bytes();assert sha(b)==pin;return json.loads(b)
def main():
 cp=load(P('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json'),CLASS_PLAN);old=load(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);role=load(D/'REPORT-BACKED-ZIP-ROLE-COMPONENT.json',ROLE);refs={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in old['files']};assert old['all_scoped_b1_b5_byte_digests_independently_verified']is True and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))
 agg=[];reports={}
 for c in cp['classes']:
  cc=collections.Counter();n=0
  for x in c['reports']:
   rp=x['report_ref'];q=load(P(rp['path']),rp['sha256']);reports[rp['path']]=q;cc.update(q['counts'])
  accepted=cc['opening_accepted']if 'opening_accepted'in cc else c['attempts'];rej=cc['opening_rejected'];assert accepted+rej==c['attempts'] and accepted==c['complete']+cc['games_*']
  agg.append(dict(class_sha256=c['class_sha256'],shards=c['shards'],report_attempts=c['attempts'],report_gameplay_accepted=accepted,report_opening_only_rejected=rej,report_complete=c['complete'],report_unresolved_gameplay=cc['games_*'],report_terminal_sample_rows=cc['sampled_terminal_games'],conservative_worker_complete_plies_upper=300*(accepted+c['complete'])+12*rej))
 largest=max(cp['classes'],key=lambda x:x['attempts']);assert largest['shards']==207 and largest['attempts']==247920 and largest['descriptor']['producer_sha256'].startswith('10813273c32f') and largest['descriptor']['engine_source_sha256'].startswith('15ff4768c44d');todo=[]
 pair=next(a for a in role['actual_pairs']if a['index']==6);p=load(D/pair['producer']['path'],pair['producer']['sha256']);i=load(D/pair['independent']['path'],pair['independent']['sha256']);assert i['producer_receipt_sha256']==pair['producer']['sha256'] and i['exact_group_member_rows_equality']is True and p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups']))
 for w in pair['terminals']:
  assert (D/w['exit_path']).read_bytes()==b'0\n'and sha(b'0\n')==w['exit_sha256'];q=load(D/w['witness']['path'],w['witness']['sha256']);assert q['actual_exit']==0 and q['no_active_process_group']is True
 for x in largest['reports'][:4]:
  base=x['report_ref']['path'].removesuffix('/REPORT.json');q=reports[x['report_ref']['path']];g=next(z for z in p['groups']if z['scope_id']==P(base).name);rg=next(z for z in role['proved_groups']if z['container_sha256']==g['container_sha256']);ali={z['expected_ref']['path']:z['expected_ref']for z in g['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};local={n:v for n,v in refs.items()if n.startswith(base+'/')};assert ali==local and len(local)==x['workers']+5 and g['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(g['member_rows'])) and rg['proof_pair']==6
  cc=q['counts'];todo.append({**x,'directory':base,'files':[local[n]for n in sorted(local)],'file_refs_sha256':sha(canon([local[n]for n in sorted(local)])),'container_sha256':g['container_sha256'],'container_paths':g['all_container_path_refs_retained'],'member_rows_sha256':g['member_rows_sha256'],'accepted':cc['opening_accepted'],'opening_rejected':cc['opening_rejected'],'unresolved':cc.get('games_*',0),'terminal_sample_rows':cc['sampled_terminal_games'],'expected_excluded':sum(cc.get(k,0)for k in ('excluded_historical_AB','excluded_claude_frozen_union','excluded_canonical_duplicate_prior_or_current'))})
 totals={k:sum(z[k]for z in todo)for k in ('attempts','accepted','opening_rejected','complete','unresolved','terminal_sample_rows','workers','retained','expected_excluded')};assert totals['attempts']==4800 and totals['accepted']==1728 and totals['opening_rejected']==3072 and totals['complete']==1643
 out=dict(schema='AG04_GEN17_REALIZED_FIRST4_PLAN_V1',scope='GEN17_REALIZED_SCOUT_V2_CLASS_FIRST4',source_run='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225',status='METADATA_ONLY_DRAFT',class_plan_sha256=CLASS_PLAN,prior_ledger_sha256=PRIOR,archive_role_component_sha256=ROLE,all_report_class_counts=agg,all_report_class_counts_sha256=sha(canon(agg)),selected_class_sha256=largest['class_sha256'],selected_class_descriptor=largest['descriptor'],selected_archive_proof_pair=pair,selected_shards=todo,selected_shards_sha256=sha(canon(todo)),selected_totals=totals,worker_complete_plies_upper=300*(totals['accepted']+totals['complete'])+12*totals['opening_rejected'],raw_body_reads=0,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 with OUT.open('xb')as f:f.write(canon(out))
 print(sha(canon(out)),len(canon(out)),totals,'file bytes',sum(sum(x['bytes']for x in z['files'])for z in todo))
if __name__=='__main__':main()
