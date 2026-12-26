#!/usr/bin/env python3
"""Metadata-only old prospective-claim source classes1..7; 18 reports, no raw reads."""
from metadata_realized_plan import *
OUT=P(__file__).parent/'GEN17-OLD-CLASSES1-7-PLAN.json'
PRODUCERS=('produce_balanced.py','produce_balanced_hashsplit.py','produce_equalgame.py','produce_equalgame_v2.py','produce_scout.py','produce_scout_v2.py','produce_scout_v3.py')
DRIVERS=('gen17-recovery/selfplay_gen17.cpp','gen17-night/selfplay_equalgame.cpp','gen17-night/selfplay_equalgame_scout.cpp')
def source_role(i):
 return dict(engine_family='BIASED'if i<=2 else'EQUALGAME'if i<=4 else'SCOUT',scout=i>=5,sample_is_played_move=i<=2,teacher_nodes=20000 if i<=4 else 40000,game_nodes=2500,worker_order='LENGTH_FAMILY_SEEDED_SHUFFLE_STRIPE'if i>=6 else'LENGTH_FAMILY_ORIGINAL_STRIPE',split='INDEX_MOD8'if i==1 else'GAME_HASH_SPLIT',terminal_policy='PYTHON_CLAIM_DRAW_TRUE_ARCHIVED',native_reason_kept=True,automatic_terminal_before_move=True,prospective_endpoint_separately_counted=True,native_python_result_mismatch_reported=True,scout_reject_opening_only=i>=5,report_separate_teacher_game_node_fields=i>=4,report_scout_node_field=i>=5,source_parity_paths_in_original_seen=i>=3,source_technical_compare_keys_in_original_seen=i==7,source_static_reserve6023_in_original_seen=False,archived_disposition_only=True,prior_holdout_selection_recomputed=False,excluded_reasons=['historical_AB','canonical_duplicate_prior_or_current'])
def main():
 cp=load(P('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json'),CLASS_PLAN);old=load(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);role=load(D/'REPORT-BACKED-ZIP-ROLE-COMPONENT.json',ROLE)
 assert len(cp['classes'])==11 and old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files'])) and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups'])) and role['actual_legal_replay']is False
 local=collections.defaultdict(dict)
 for x in old['files']:
  p=P(x['path']);local[str(p.parent)][x['path']]={k:x[k]for k in ('path','sha256','bytes')}
 cls=cp['classes'][1:8];rmap={}
 for z in role['proved_groups']:
  ids={P(n).name.removeprefix('GEN17-Independent-').removesuffix('.zip')for n in z['paths'] if str(P(n).parent)=='gen17-night'}
  assert len(ids)==1;sid=next(iter(ids));assert sid not in rmap;rmap[sid]=z
 pairs={a['index']:a for a in role['actual_pairs']};selected_pair_ids=sorted({rmap[P(x['report_ref']['path']).parent.name]['proof_pair']for c in cls for x in c['reports']});gmap={}
 for j in selected_pair_ids:
  a=pairs[j];p=load(D/a['producer']['path'],a['producer']['sha256']);i=load(D/a['independent']['path'],a['independent']['sha256'])
  assert len((D/a['producer']['path']).read_bytes())==a['producer']['bytes'] and len((D/a['independent']['path']).read_bytes())==a['independent']['bytes']
  assert p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups']))
  if j==2:
   assert i['bindings']['producer_receipt_sha256']==a['producer']['sha256'] and i['exact_member_row_equality']is True and len(a['exit_paths'])==2 and all((D/x).read_bytes()==b'0\n'for x in a['exit_paths'])
  else:
   assert j>=3 and i['producer_receipt_sha256']==a['producer']['sha256'] and i['exact_group_member_rows_equality']is True
   for w in a['terminals']:
    assert (D/w['exit_path']).read_bytes()==b'0\n'and sha(b'0\n')==w['exit_sha256'];q=load(D/w['witness']['path'],w['witness']['sha256']);assert q['actual_exit']==0 and q['no_active_process_group']is True and q['terminal_block_reason']is None
  for g in p['groups']:
   assert g['scope_id']not in gmap;gmap[g['scope_id']]=g
 keys=('attempts','accepted','opening_rejected','complete','unresolved','terminal_sample_rows','workers','retained','expected_excluded')
 def summarize(rows):
  t={k:sum(z[k]for z in rows)for k in keys};return dict(totals=t,files=sum(len(z['files'])for z in rows),file_bytes=sum(f['bytes']for z in rows for f in z['files']),worker_complete_plies_upper=300*(t['accepted']+t['complete'])+12*t['opening_rejected'])
 scopes=[]
 for j,c in enumerate(cls,1):
  policy=source_role(j);prod='gen17-night/'+PRODUCERS[j-1];driver=DRIVERS[0 if j<=2 else 1 if j<=4 else 2];s=c['descriptor'];assert sha(P(prod).read_bytes())==s['producer_sha256'] and sha(P(driver).read_bytes())==s['engine_source_sha256'];todo=[]
  for x in c['reports']:
   rp=x['report_ref'];base=str(P(rp['path']).parent);sid=P(base).name;q=load(P(rp['path']),rp['sha256']);rg=rmap[sid];g=gmap[sid]
   assert q['producer_sha256']==s['producer_sha256'] and q['engine_source_sha256']==s['engine_source_sha256'] and q['training_authorized']is False and 'static_technical_reserve_sha256'not in q
   assert ('all_teacher_actual_nodes'in q)==('all_game_actual_nodes'in q)==policy['report_separate_teacher_game_node_fields'] and ('all_scout_actual_nodes'in q)==policy['report_scout_node_field'] and ('used_parity_paths_sha256'in q)==policy['report_separate_teacher_game_node_fields']
   assert g['container_sha256']==rg['container_sha256'] and g['all_container_path_refs_retained']==rg['paths']and g['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(g['member_rows']))
   rr=local[base];ali={z['expected_ref']['path']:z['expected_ref']for z in g['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
   assert ali==rr and set(rr)=={base+'/'+n for n in names} and set(q['files'])==(names-{'REPORT.json'})|stderr and all(q['files'][n]==rr[base+'/'+n]['sha256']for n in names-{'REPORT.json'})and all(q['files'][n]==sha(b'')for n in stderr)
   assert {z.name for z in P(base).iterdir()}==names|stderr and all(P(path).stat().st_size==z['bytes']for path,z in rr.items()) and all((P(base)/n).stat().st_size==0 for n in stderr)
   cc=q['counts'];assert ('opening_accepted'in cc)==policy['scout'] and ('opening_rejected'in cc)==policy['scout'];ex=sum(cc.get('excluded_'+k,0)for k in policy['excluded_reasons'])
   assert 'excluded_claude_frozen_union'not in cc
   row={**x,'directory':base,'files':[rr[n]for n in sorted(rr)],'file_refs_sha256':sha(canon([rr[n]for n in sorted(rr)])),'container_sha256':g['container_sha256'],'container_paths':g['all_container_path_refs_retained'],'member_rows_sha256':g['member_rows_sha256'],'accepted':cc.get('opening_accepted',x['attempts']),'opening_rejected':cc.get('opening_rejected',0),'unresolved':cc.get('games_*',0),'terminal_sample_rows':cc['sampled_terminal_games'],'expected_excluded':ex,'archive_proof_pair_index':rg['proof_pair'],'report_counts':cc,'original_seen_prior_canonical_keys':q['seen_prior_canonical_keys'],'original_historical_union_size':q['known_historical_union']}
   assert row['accepted']+row['opening_rejected']==row['attempts'] and row['complete']+row['unresolved']==row['accepted'];todo.append(row)
  scopes.append(dict(class_index=j,class_sha256=c['class_sha256'],descriptor=s,producer_source_ref=dict(path=prod,sha256=s['producer_sha256']),driver_source_ref=dict(path=driver,sha256=s['engine_source_sha256']),semantics=policy,ordered_shards=todo,ordered_shards_sha256=sha(canon(todo)),summary=summarize(todo),first_gate_shard=todo[0]['directory'],first_gate_shard_sha256=sha(canon(todo[0])),first_gate_actual_dual_terminal_required=True))
 allrows=[x for c in scopes for x in c['ordered_shards']];summary=summarize(allrows);assert len(allrows)==18 and len({x['directory']for x in allrows})==18 and summary['totals']['attempts']==32600
 out=dict(schema='AG04_GEN17_OLD_CLASSES1_7_METADATA_PLAN_V1',scope='GEN17_OLD_PROSPECTIVE_CLAIM_CLASSES1_7_DISTINCT',status='METADATA_ONLY_DRAFT',source_run='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225',class_plan_sha256=CLASS_PLAN,prior_ledger_sha256=PRIOR,archive_role_component_sha256=ROLE,archive_proof_pairs=[pairs[j]for j in selected_pair_ids],ordered_distinct_scopes=scopes,ordered_distinct_scopes_sha256=sha(canon(scopes)),summary=summary,raw_body_reads=0,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 b=canon(out)
 with OUT.open('xb')as f:f.write(b)
 print(sha(b),len(b),summary,'pairs',selected_pair_ids)
if __name__=='__main__':main()
