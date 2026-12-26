#!/usr/bin/env python3
"""Distinct 384 hardware benchmark raw legal-history/identity scope only, no teacher recomputation."""
import argparse,collections,datetime as dt,hashlib,importlib.util,os,pathlib,resource,time
P=pathlib.Path
BASE='bt-feature-audit/dot-hardware-bench';LEDGER='day25-expansion/agent05-quarantine-outer-inventory'
SCOPE='AG04_HARDWARE_384_RAW_PREFIX_PROOF_V1';RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
HELPER_SHA='903d6a83a14f64b05df2648507a2f702d30bd47ab893196c7337bef8642505f1'
HELPER=P(__file__).resolve().parent.parent/'agent04-early-prefix-proof/early_prefix.py'
sha=lambda b:hashlib.sha256(b).hexdigest()
if sha(HELPER.read_bytes())!=HELPER_SHA:raise ValueError('exact reviewed replay helper missing')
spec=importlib.util.spec_from_file_location('AG04_early_replay_helper',HELPER);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
need=h.need;canon=h.canon;parse=h.parse;now=h.now
PIN={k:h.PIN[k]for k in ('E110-B5-ACTUAL.json','E110-B5-AG07-ACTUAL.json','B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json','E110-TELEMETRY-AG07-RETRY-ACTUAL.json')}
SRC={BASE+'/run.py':'4ba5d7d81e042727032224b0d4e8b9d662786482dc5b0fe52002fd08a026f330',BASE+'/selfplay_speed.json':'679e5a1052d2f7c0cb5332061b5a3035ee6b5ad71b83aab65589f1b03f6e2d5b','kaggle-pilot-source/SOURCE_MANIFEST.json':'495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855',**{k:h.SRC[k]for k in ('kaggle-pilot-source/tools/nnue_data.py','kaggle-pilot-source/tools/nnue_datagen_native.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
CONFIG={0:'9e04851ccefa0617dbb8964a8e6d6b81cdea7b3e2702b96ad8bdb6403c8de4df',1:'2775b19ded4e72bb506322e07bc24cc2aa270dd2b44a6362c6923bf5cddcc48d'};NATIVE='093ca5c3104185309c036518f9371f61c842df27f8f3983a112b7023a98f232a'
GROUPS=[(w,r)for w in (1,2,4,8)for r in (0,1)]
MAX_RECEIPT=2**20;FLOOR=3017867264

def groupdir(w,r):return BASE+f'/bench-selfplay-{w}-{r}'
def raw_path(w,r,i):return groupdir(w,r)+f'/games/{i:09d}.json'
def expected_scope():return {raw_path(w,r,i)for w,r in GROUPS for i in range(48)}
def group_refs(refs):
 need(set(refs)==expected_scope() and len(refs)==384 and sum(x['bytes']for x in refs.values())==3244040,'exact 8×48 raw scope')
 aliases=collections.defaultdict(list)
 for p,x in refs.items():aliases[x['sha256'],x['bytes']].append(p)
 need(len(aliases)==96 and all(len(a)==4 for a in aliases.values()),'actual exact byte alias multiplicity')
 # Same seed and index across worker-count replicates; retain and independently replay all four paths.
 for r in (0,1):
  for i in range(48):need(len({(refs[raw_path(w,r,i)]['sha256'],refs[raw_path(w,r,i)]['bytes'])for w in (1,2,4,8)})==1,'same seed/index byte identity')
 return aliases

def preflight(f):
 docs={k:parse(f.read(LEDGER+'/'+k,v))for k,v in PIN.items()};p=docs['E110-B5-ACTUAL.json'];q=docs['E110-B5-AG07-ACTUAL.json'];need(p['file_count']==q['file_count']==2384 and q['producer_receipt_sha256']==PIN['E110-B5-ACTUAL.json'] and q['independent_exact_file_digest_equality']is True and p['files_sha256']==q['files_sha256']==sha(canon(p['files'])),'exact prior B5 actual pair')
 rr={k:v for k,v in h.refs(p['files']).items()if k.startswith(BASE+'/bench-selfplay-')};aliases=group_refs(rr)
 td=docs['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'];ti=docs['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'];need(ti['draft_sha256']==PIN['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json']and ti['stats_files_sha256']==td['files_sha256']==sha(canon(td['files']))and ti['all_stats_byte_sha_equal']is True and ti['all_raw_game_digest_links_exact']is True,'exact independent telemetry support metadata');tt={x['game_raw_path']:x for x in td['files']if x['path'].startswith(BASE+'/bench-selfplay-')};need(set(tt)==set(rr)and len(tt)==384 and sum(x['bytes']for x in tt.values())==105425,'exact hardware stats support subset')
 sources={k:f.read(k,v)for k,v in SRC.items()};sm=parse(sources['kaggle-pilot-source/SOURCE_MANIFEST.json']);need(sm['ref']=='723c1744992f3df3c0a618033aadab7ba8546b12','source manifest ref');speeds=parse(sources[BASE+'/selfplay_speed.json']);need(type(speeds)is list and [(x['workers'],x['replicate'])for x in speeds]==GROUPS,'exact original measurement cohort order');cfgs={}
 for w,r in GROUPS:
  folder=groupdir(w,r);g=f.root/folder/'games';need({str(x.relative_to(f.root))for x in g.iterdir()}=={raw_path(w,r,i)for i in range(48)},'actual exact group raw file set')
  cfg=parse(f.read(folder+'/config.json',CONFIG[r]));native=parse(f.read(folder+'/native.json',NATIVE));need(sha(canon(cfg))==CONFIG[r]and cfg['schema']==1 and cfg['seed']==26231201+r and cfg['nodes']==4000 and cfg['fast_nodes']==1000 and cfg['random_plies']==10 and cfg['sample_every']==3 and cfg['max_plies']==300 and cfg['hash_mb']==16 and cfg['generator_sha256']==SRC['kaggle-pilot-source/tools/nnue_data.py']and cfg['source_commit']==sm['ref'] and cfg['python_chess']=='1.11.2' and cfg['engine_sha256']==native['uci_engine_sha256'] and 'eval_file_sha256'not in cfg,'exact benchmark config/source identity');cfgs[w,r]=cfg
  for i in range(48):
   x=rr[raw_path(w,r,i)];t=tt[x['path']];need(t['game_index']==i and t['schema_type']=='native_telemetry'and t['game_raw_sha256']==x['sha256']and t['game_raw_bytes']==x['bytes']and t['path']==folder+f'/stats/{i:09d}.json'and h.issha(t['sha256']),'exact raw/stats metadata link')
  row=speeds[GROUPS.index((w,r))];need(row['games']==48 and row['plies']==(5807 if r==0 else 5765)and row['samples']==(1791 if r==0 else 1778)and row['python_fallbacks']==0,'historical group aggregate metadata')
 return rr,aliases,cfgs,speeds

def prove(f,rr,cfgs,speeds,guard,expected_totals=(384,46288,14276)):
 ledger=[];summary=[];total=collections.Counter()
 for w,r in GROUPS:
  subtotal=collections.Counter();results=collections.Counter()
  for i in range(48):
   guard();path=raw_path(w,r,i);x=rr[path];g=parse(f.read(path,x['sha256'],x['bytes'],cap=65536));z=h.verify_game(g,cfgs[w,r],i,{},guard)
   need(z['selected_samples']==0,'no selected label/sample cohort');ledger.append({**x,**z,'workers':w,'replicate':r,'game_index':i});subtotal.update({k:z[k]for k in ('plies','samples','post_ply9_paths')});results[z['result']]+=1
  row=speeds[GROUPS.index((w,r))];need(subtotal['plies']==row['plies']and subtotal['samples']==row['samples'],'actual group aggregate metadata discrepancy')
  summary.append(dict(workers=w,replicate=r,raw_paths_replayed=48,path_plies=subtotal['plies'],raw_sample_rows=subtotal['samples'],post_ply9_paths=subtotal['post_ply9_paths'],results=dict(results)));total.update(subtotal)
 need((len(ledger),total['plies'],total['samples'])==expected_totals,'actual full exact hardware scope totals')
 return ledger,summary,total

def run(root,leasepath,lease_sha,out):
 need(leasepath.is_file()and not leasepath.is_symlink()and leasepath.stat().st_size<=65536,'lease file');raw=leasepath.read_bytes();doc=parse(raw);need(h.issha(lease_sha)and sha(raw)==lease_sha and raw==canon(doc),'exact external lease SHA');lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=300,'current separate hardware proof lease');self_sha=sha(P(__file__).read_bytes())
 expected=dict(schema='RAM_AG04_HARDWARE_384_PROOF_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=self_sha,reviewed_replay_helper_sha256=HELPER_SHA,prior_receipt_pins=PIN,source_pins=SRC,config_pins={str(k):v for k,v in CONFIG.items()},native_pin=NATIVE,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=MAX_RECEIPT,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=FLOOR,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive=True,no_other_heavy_jobs=True,hardware_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(h.identical(doc,expected) and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-') and h.strict(doc['cpu']) and doc['cpu']in os.sched_getaffinity(0),'exact typed root lease');os.sched_setaffinity(0,{doc['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));start=time.monotonic();deadline=start+(hi-now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();need(now()<hi and t<deadline,'absolute hardware proof deadline')
  if t-last[0]>=1:
   fs=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));need(fs.f_bavail*fs.f_frsize>=FLOOR+MAX_RECEIPT and mem>=1024**3,'live disk/memory floor');last[0]=t
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'fresh scoped receipt');f=h.Files(root,guard);ch=P(h.chess.__file__).resolve().parent;need(ch==root/'gen17-night/deps/chess'and h.chess.__version__=='1.11.2'and {x.name:sha(x.read_bytes())for x in ch.glob('*.py')}==h.CHESS,'exact reviewed independent chess package')
 rr,aliases,cfgs,speeds=preflight(f);ledger,groups,total=prove(f,rr,cfgs,speeds,guard);f.close();need(leasepath.read_bytes()==raw,'lease drift')
 receipt=dict(schema='AG04_HARDWARE_384_RAW_PREFIX_PROOF_RECEIPT_V1',scope=SCOPE,status='SCOPED_HARDWARE_RAW_PREFIX_PROOF_REVIEW_PENDING',source_run=RUN,verifier_sha256=self_sha,reviewed_replay_helper_sha256=HELPER_SHA,root_lease_sha256=lease_sha,prior_receipt_pins=PIN,source_pins=SRC,config_pins={str(k):v for k,v in CONFIG.items()},native_pin=NATIVE,actual_raw_paths_replayed=384,actual_raw_bytes=sum(x['bytes']for x in ledger),exact_byte_alias_groups=96,all_raw_path_refs_retained=True,no_alias_dedupe_authorized=True,all_scoped_full_histories_legal=True,actual_path_plies=total['plies'],actual_sample_rows_linked=total['samples'],post_ply9_path_records=total['post_ply9_paths'],groups=groups,raw_file_ledger=ledger,raw_file_ledger_sha256=sha(canon(ledger)),stats_metadata_only=True,teacher_recomputed=False,teacher_label_linkage_performed=False,benchmark_fen_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 b=canon(receipt);need(len(b)<=MAX_RECEIPT,'hardware receipt cap');print(h.finish_receipt(f,leasepath,raw,out,b,root,guard),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--lease',type=P,required=True);a.add_argument('--lease-sha256',required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha256,x.out)
