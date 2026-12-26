#!/usr/bin/env python3
"""Build full class8 metadata-only inventory; no raw history or archived payload opens."""
from metadata_realized_plan import *
PREVIOUS_PLAN='7bc770b63d1e6d9835fe5de281e0c25cecda0119eb8cb3d3304d71b771875401'
PREVIOUS_REL=P(__file__).parent/'GEN17-REALIZED-CLASS9-PLAN.json'
SOURCE='12893bf49602b3c8256d8da3c3ca30812ff3f84da80d7da811323a94e487f391'
SOURCE_REL=P('gen17-night/produce_scout_v4_realized.py')
OUT=P(__file__).parent/'GEN17-REALIZED-CLASS8-PLAN.json'
def main():
 cp=load(P('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json'),CLASS_PLAN);old=load(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);role=load(D/'REPORT-BACKED-ZIP-ROLE-COMPONENT.json',ROLE);previous=load(PREVIOUS_REL,PREVIOUS_PLAN)
 assert old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files'])) and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups'])) and role['actual_legal_replay']is False
 local=collections.defaultdict(dict)
 for x in old['files']:
  p=P(x['path']);local[str(p.parent)][x['path']]={k:x[k]for k in ('path','sha256','bytes')}
 cl=cp['classes'][8];assert len(cl['reports'])==cl['shards']==40 and cl['attempts']==49680 and cl['descriptor']['producer_sha256']==SOURCE
 prior_source=P('gen17-night/produce_scout_v4_realized_v2.py').read_bytes();source=SOURCE_REL.read_bytes();assert sha(prior_source)==previous['selected_class_descriptor']['producer_sha256'] and sha(source)==SOURCE and prior_source.replace(b"static_reserve=P/'static-tech-fresh-20261225/full-path-keys.txt'\nassert sha(static_reserve)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'\nstatic_keys=static_reserve.read_text().splitlines();assert len(static_keys)==6023 and len(set(static_keys))==6023\nseen.update(static_keys)\n",b'').replace(b",'static_technical_reserve_sha256':sha(static_reserve)",b'')==source
 assert {k:v for k,v in cl['descriptor'].items()if k!='producer_sha256'}=={k:v for k,v in previous['selected_class_descriptor'].items()if k!='producer_sha256'}
 rmap={}
 for z in role['proved_groups']:
  ids={P(n).name.removeprefix('GEN17-Independent-').removesuffix('.zip')for n in z['paths'] if str(P(n).parent)=='gen17-night'}
  assert len(ids)==1; sid=next(iter(ids));assert sid not in rmap;rmap[sid]=z
 pairs={a['index']:a for a in role['actual_pairs']};selected_pair_ids=sorted({rmap[P(x['report_ref']['path']).parent.name]['proof_pair']for x in cl['reports']})
 gmap={}
 for j in selected_pair_ids:
  a=pairs[j];p=load(D/a['producer']['path'],a['producer']['sha256']);i=load(D/a['independent']['path'],a['independent']['sha256'])
  assert len((D/a['producer']['path']).read_bytes())==a['producer']['bytes'] and len((D/a['independent']['path']).read_bytes())==a['independent']['bytes']
  assert i['producer_receipt_sha256']==a['producer']['sha256'] and i['exact_group_member_rows_equality']is True and p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups']))
  for w in a['terminals']:
   assert (D/w['exit_path']).read_bytes()==b'0\n'and sha(b'0\n')==w['exit_sha256'];q=load(D/w['witness']['path'],w['witness']['sha256']);assert q['actual_exit']==0 and q['no_active_process_group']is True and q['terminal_block_reason']is None
  for g in p['groups']:
   assert g['scope_id']not in gmap;gmap[g['scope_id']]=g
 todo=[]
 for x in cl['reports']:
  rp=x['report_ref'];base=str(P(rp['path']).parent);sid=P(base).name;q=load(P(rp['path']),rp['sha256']);rg=rmap[sid];g=gmap[sid]
  assert g['container_sha256']==rg['container_sha256'] and g['all_container_path_refs_retained']==rg['paths']and g['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(g['member_rows']))
  rr=local[base];ali={z['expected_ref']['path']:z['expected_ref']for z in g['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
  assert ali==rr and set(rr)=={base+'/'+n for n in names} and set(q['files'])==(names-{'REPORT.json'})|stderr and all(q['files'][n]==rr[base+'/'+n]['sha256']for n in names-{'REPORT.json'})and all(q['files'][n]==sha(b'')for n in stderr)
  assert {z.name for z in P(base).iterdir()}==names|stderr and all(P(path).stat().st_size==z['bytes']for path,z in rr.items()) and all((P(base)/n).stat().st_size==0 for n in stderr)
  assert q['producer_sha256']==SOURCE and 'static_technical_reserve_sha256'not in q
  cc=q['counts'];row={**x,'directory':base,'files':[rr[n]for n in sorted(rr)],'file_refs_sha256':sha(canon([rr[n]for n in sorted(rr)])),'container_sha256':g['container_sha256'],'container_paths':g['all_container_path_refs_retained'],'member_rows_sha256':g['member_rows_sha256'],'accepted':cc['opening_accepted'],'opening_rejected':cc['opening_rejected'],'unresolved':cc.get('games_*',0),'terminal_sample_rows':cc['sampled_terminal_games'],'expected_excluded':sum(cc.get(k,0)for k in ('excluded_historical_AB','excluded_claude_frozen_union','excluded_canonical_duplicate_prior_or_current')),'archive_proof_pair_index':rg['proof_pair']}
  assert row['accepted']+row['opening_rejected']==row['attempts'] and row['complete']+row['unresolved']==row['accepted'];todo.append(row)
 assert not {x['directory']for x in todo}&{x['directory']for x in previous['ordered_shards']} and all(244700000<=x['seed_start']<=x['seed_end_inclusive']<244752080 for x in todo)
 keys=('attempts','accepted','opening_rejected','complete','unresolved','terminal_sample_rows','workers','retained','expected_excluded')
 def summarize(rows):
  t={k:sum(z[k]for z in rows)for k in keys};return dict(totals=t,files=sum(len(z['files'])for z in rows),file_bytes=sum(f['bytes']for z in rows for f in z['files']),worker_complete_plies_upper=300*(t['accepted']+t['complete'])+12*t['opening_rejected'])
 summary=summarize(todo);t=summary['totals'];assert tuple(t[k]for k in keys[:6])==(49680,17379,32301,16596,783,487394)
 chunks=[]
 for j in range(0,len(todo),2):
  rows=todo[j:j+2];chunks.append(dict(index=len(chunks),start_ordinal=j,end_ordinal_exclusive=j+len(rows),shard_rows_sha256=sha(canon(rows)),archive_proof_pair_indices=sorted({r['archive_proof_pair_index']for r in rows}),**summarize(rows)))
 out=dict(schema='AG04_GEN17_REALIZED_CLASS8_FULL_PLAN_V1',scope='GEN17_REALIZED_SCOUT_V1_CLASS8_ALL40',status='METADATA_ONLY_DRAFT',source_run=previous['source_run'],class_plan_sha256=CLASS_PLAN,class9_comparison_plan_sha256=PREVIOUS_PLAN,producer_delta_old_missing_static_reserve_6023_and_report_field=True,prior_holdout_selection_recomputed=False,prior_ledger_sha256=PRIOR,archive_role_component_sha256=ROLE,selected_class_sha256=cl['class_sha256'],selected_class_descriptor=cl['descriptor'],archive_proof_pairs=[pairs[j]for j in selected_pair_ids],ordered_shards=todo,ordered_shards_sha256=sha(canon(todo)),summary=summary,chunks=chunks,chunks_sha256=sha(canon(chunks)),first2_requires_new_dual_actual_terminal=True,raw_body_reads=0,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 b=canon(out)
 with OUT.open('xb')as f:f.write(b)
 print(sha(b),len(b),summary,len(chunks),'pairs',selected_pair_ids)
if __name__=='__main__':main()
