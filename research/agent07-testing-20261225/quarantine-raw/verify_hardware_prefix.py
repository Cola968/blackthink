#!/usr/bin/env python3
"""Independent hardware384 legal-history proof; no deduped path counts or teacher work."""
import argparse,collections as C,datetime as dt,os,pathlib,resource,time
import verify_early_prefix as e
P=pathlib.Path
RUN=e.RUN;SCOPE='AG04_HARDWARE_384_RAW_PREFIX_PROOF_V1';BASE='bt-feature-audit/dot-hardware-bench';LEDGER=e.LEDGER
PRODUCER='dbf7717d41ac100b37f53c7878a30ed5ee790d09709eb7a064449b705fc512ed'
HELPER='01da3d13a989b483577511ff6a5e8a1ad275cd5c83aeffb6d477ed213df9d88f'
PINS={k:e.PINS[k]for k in ('E110-B5-ACTUAL.json','E110-B5-AG07-ACTUAL.json','B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json','E110-TELEMETRY-AG07-RETRY-ACTUAL.json')}
SRC={BASE+'/run.py':'4ba5d7d81e042727032224b0d4e8b9d662786482dc5b0fe52002fd08a026f330',BASE+'/selfplay_speed.json':'679e5a1052d2f7c0cb5332061b5a3035ee6b5ad71b83aab65589f1b03f6e2d5b','kaggle-pilot-source/SOURCE_MANIFEST.json':'495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855',**{k:e.SRC[k]for k in ('kaggle-pilot-source/tools/nnue_data.py','kaggle-pilot-source/tools/nnue_datagen_native.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
CONFIG={0:'9e04851ccefa0617dbb8964a8e6d6b81cdea7b3e2702b96ad8bdb6403c8de4df',1:'2775b19ded4e72bb506322e07bc24cc2aa270dd2b44a6362c6923bf5cddcc48d'};NATIVE='093ca5c3104185309c036518f9371f61c842df27f8f3983a112b7023a98f232a'
req=e.req;sha=e.sha;canon=e.canon
def directory(w,r):return BASE+f'/bench-selfplay-{w}-{r}'
def names():return {directory(w,r)+f'/games/{i:09d}.json'for w in (1,2,4,8)for r in (0,1)for i in range(48)}
def groups(refs):
 req(set(refs)==names() and len(refs)==384 and sum(x['bytes']for x in refs.values())==3244040,'exact hardware scope')
 by=C.Counter((x['sha256'],x['bytes'])for x in refs.values());req(len(by)==96 and set(by.values())=={4},'exact byte alias multiplicity')
 for r in (0,1):
  for i in range(48):
   req(len({(refs[directory(w,r)+f'/games/{i:09d}.json']['sha256'],refs[directory(w,r)+f'/games/{i:09d}.json']['bytes'])for w in (1,2,4,8)})==1,'same seed/index byte equality')
 return by
def main():
 a=argparse.ArgumentParser()
 for k in ['root','producer','producer-lease','producer-receipt','verification-lease','verification-lease-sha256','out']:a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n,cap=2*2**20):
  f=root/n;req(f.resolve()==f and f.is_file()and f.stat().st_size<=cap,'bounded immutable metadata');return f.read_bytes()
 req(sha(read(q.producer))==PRODUCER and sha(P(e.__file__).read_bytes())==HELPER,'exact producer/independent replay helper')
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);req(sha(lb)==q.verification_lease_sha256,'exact external lease SHA')
 p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0) and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent scope lease')
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_HARDWARE_384_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_replay_helper_sha256=HELPER,producer_sha256=PRODUCER,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_hardware_prefix_process=True,exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_hardware_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact root lease/CPU')
 resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard)
 req(p['schema']=='AG04_HARDWARE_384_RAW_PREFIX_PROOF_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_HARDWARE_RAW_PREFIX_PROOF_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER==pl['verifier_sha256'] and p['prior_receipt_pins']==PINS==pl['prior_receipt_pins'] and p['source_pins']==SRC==pl['source_pins'] and p['config_pins']=={str(k):v for k,v in CONFIG.items()}==pl['config_pins'] and p['native_pin']==NATIVE==pl['native_pin'],'exact producer actual scope')
 for k in ('teacher_recomputed','teacher_label_linkage_performed','benchmark_fen_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('all_raw_path_refs_retained','no_alias_dedupe_authorized','all_scoped_full_histories_legal','stats_metadata_only'):req(p[k]is True,'producer scope '+k)
 docs={n:e.decode(f.read(LEDGER+'/'+n,h))for n,h in PINS.items()};b=docs['E110-B5-ACTUAL.json'];i=docs['E110-B5-AG07-ACTUAL.json'];req(i['producer_receipt_sha256']==PINS['E110-B5-ACTUAL.json'] and i['independent_exact_file_digest_equality']is True and b['files_sha256']==i['files_sha256']==sha(canon(b['files'])) and len(b['files'])==2384,'exact prior B5 pair')
 refs={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in b['files']if x['path'].startswith(BASE+'/bench-selfplay-')};groups(refs)
 td=docs['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'];ti=docs['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'];req(ti['draft_sha256']==PINS['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'] and ti['all_stats_byte_sha_equal']is True and ti['all_raw_game_digest_links_exact']is True and ti['stats_files_sha256']==td['files_sha256']==sha(canon(td['files'])),'exact independent telemetry support')
 stats={x['game_raw_path']:x for x in td['files']if x['path'].startswith(BASE+'/bench-selfplay-')};req(set(stats)==set(refs)and len(stats)==384,'exact stats subset')
 source={n:f.read(n,h)for n,h in SRC.items()};speeds=e.decode(source[BASE+'/selfplay_speed.json']);req([(x['workers'],x['replicate'])for x in speeds]==[(w,r)for w in (1,2,4,8)for r in (0,1)],'exact measurement order')
 ch=P(e.chess.__file__).resolve().parent;req(ch==root/'gen17-night/deps/chess' and e.chess.__version__=='1.11.2' and {x.name for x in ch.glob('*.py')}==set(e.CHESS),'exact chess package')
 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 ledger=[];summary=[];total=C.Counter()
 for w in (1,2,4,8):
  for r in (0,1):
   d=directory(w,r);cfg=e.decode(f.read(d+'/config.json',CONFIG[r]));native=e.decode(f.read(d+'/native.json',NATIVE));req(cfg['seed']==26231201+r and cfg['nodes']==4000 and cfg['fast_nodes']==1000 and cfg['random_plies']==10 and cfg['sample_every']==3 and cfg['max_plies']==300 and cfg['hash_mb']==16 and cfg['engine_sha256']==native['uci_engine_sha256'] and 'eval_file_sha256'not in cfg,'exact benchmark config')
   req({str(x.relative_to(root))for x in (root/d/'games').iterdir()}=={d+f'/games/{j:09d}.json'for j in range(48)},'actual exact raw path set')
   subtotal=C.Counter();outcomes=C.Counter()
   for j in range(48):
    n=d+f'/games/{j:09d}.json';x=refs[n];s=stats[n];req((s['game_raw_path'],s['game_raw_sha256'],s['game_raw_bytes'],s['game_index'],s['schema_type'],s['path'])==(n,x['sha256'],x['bytes'],j,'native_telemetry',d+f'/stats/{j:09d}.json'),'exact stats metadata link')
    z=e.game(e.decode(f.read(n,x['sha256'],x['bytes'])),cfg,j,{},guard)
    req(z['selected_samples']==0,'no selected scope');ledger.append({**x,**z,'workers':w,'replicate':r,'game_index':j});subtotal.update({k:z[k]for k in ('plies','samples','post_ply9_paths')});outcomes[z['result']]+=1
   row=next(x for x in speeds if (x['workers'],x['replicate'])==(w,r));req(row['games']==48 and row['plies']==subtotal['plies']==(5807 if r==0 else 5765)and row['samples']==subtotal['samples']==(1791 if r==0 else 1778)and row['python_fallbacks']==0,'exact historical group totals')
   summary.append(dict(workers=w,replicate=r,raw_paths_replayed=48,path_plies=subtotal['plies'],raw_sample_rows=subtotal['samples'],post_ply9_paths=subtotal['post_ply9_paths'],results=dict(outcomes)));total.update(subtotal)
 req(ledger==p['raw_file_ledger'] and sha(canon(ledger))==p['raw_file_ledger_sha256'] and summary==p['groups'] and (len(ledger),total['plies'],total['samples'])==(384,46288,14276) and (p['actual_raw_paths_replayed'],p['actual_path_plies'],p['actual_sample_rows_linked'],p['actual_raw_bytes'],p['exact_byte_alias_groups'],p['post_ply9_path_records'])==(384,46288,14276,3244040,96,total['post_ply9_paths']),'independent exact full hardware ledger')
 def terminal():
  f.terminal();req(read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'terminal exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_HARDWARE_384_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,agent='AG07',status='SCOPED_HARDWARE_RAW_PREFIX_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,raw_file_ledger_sha256=sha(canon(ledger)),actual_raw_paths_replayed=384,actual_path_plies=total['plies'],actual_sample_rows_linked=total['samples'],post_ply9_path_records=total['post_ply9_paths'],actual_raw_bytes=3244040,exact_byte_alias_groups=96,exact_independent_raw_ledger_equality=True,all_raw_path_refs_retained=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,teacher_label_linkage_performed=False,benchmark_fen_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
