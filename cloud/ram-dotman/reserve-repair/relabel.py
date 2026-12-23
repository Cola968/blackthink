#!/usr/bin/env python3
"""Private CPU-only matched-label candidate experiment. No engine/trainer mutation.
Teacher is the exact classical source build, not a champion. 10k common scout;
random vs adaptive 40k upgrades on the same row universe with matched quotas.
Nominal caps match across arms; last completed-iteration nodes are NOT actual total cost.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, random, shutil, struct, subprocess, sys, tarfile, time
from collections import defaultdict, Counter
from pathlib import Path
import chess, chess.engine

COMMIT='723c1744992f3df3c0a618033aadab7ba8546b12'
SCOUT=2500; MID=10000; DEEP=40000; REF=200000

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
def read(p): return json.loads(p.read_text())
def write(p,x): p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def require(ok,msg):
 if not ok: raise ValueError(msg)
def unpack(archive, target):
 target.mkdir()
 with tarfile.open(archive,'r:gz') as t:
  members=t.getmembers()
  require(len(members)<100000 and sum(m.size for m in members)<4*1024**3,'archive bounds')
  require(all((m.isfile() or m.isdir()) and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts for m in members),'unsafe archive')
  t.extractall(target,filter='data')

def budget_strata(groups,n):
 # proportional allocation with deterministic remainder, no stratum oversubscription
 total=sum(map(len,groups.values())); require(0<n<=total,'sample size invalid')
 quota={k:n*len(g)//total for k,g in groups.items()}
 remain=n-sum(quota.values())
 ordered=sorted(groups,key=lambda k:(-(n*len(groups[k])%total),k))
 for k in ordered[:remain]: quota[k]+=1
 return quota

def filter_record_bytes(data,key_fn,forbidden):
 require(len(data)%32==0,'unaligned record bytes')
 return b''.join(data[i:i+32] for i in range(0,len(data),32) if key_fn(data[i:i+32]) not in forbidden)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--input',type=Path,required=True,help='directory containing CANDIDATE_REPORT.json, pack-10k, export.tar.gz, train-games.tar.gz, sealed-reserve-lines.uci')
 p.add_argument('--source',type=Path,required=True); p.add_argument('--engine',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True); p.add_argument('--scratch',type=Path,required=True)
 p.add_argument('--seed',type=int,default=2026122311); p.add_argument('--scout',type=int,default=8192); p.add_argument('--deep',type=int,default=2048)
 p.add_argument('--reference',type=int,default=128); p.add_argument('--workers',type=int,default=4)
 p.add_argument('--max-seconds',type=int,default=3600)
 a=p.parse_args(); t0=time.monotonic()
 require(1<=a.workers<=min(4,len(os.sched_getaffinity(0))), 'workers out of bounds')
 require(not Path('/dev/nvidia0').exists(),'CPU only: disable accelerator')
 require(1<=a.deep<=a.scout<=16384 and 1<=a.reference<=256,'bounded sample configuration')
 require(not a.output.exists() and not a.scratch.exists(),'never overwrite prior run')
 a.output.mkdir(parents=True); a.scratch.mkdir(parents=True)
 sys.path.insert(0,str(a.source/'tools'))
 import nnue_data as nd, nnue_pack as pk
 # Source manifest verification + reproducible classical binary from parent notebook cell.
 sm=read(a.source/'SOURCE_MANIFEST.json')
 require(sha(a.source/'SOURCE_MANIFEST.json')=='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855','pinned source manifest mismatch')
 require(sm['ref']==COMMIT,'source commit mismatch')
 for path,h in sm['sha256'].items(): require(sha(a.source/path)==h,'source hash mismatch '+path)
 report=read(a.input/'CANDIDATE_REPORT.json'); require(report['source_commit']==COMMIT,'candidate commit mismatch')
 require(type(report['reserve_exact_or_mirror_hits']) is int and report['reserve_exact_or_mirror_hits']>=0 and report['games']==10000,'candidate report invalid')
 require(report['pack_sha256']=='27d6e0f635a9ce100c30e725f95d55b25167223f8e4adc8d98e010ffaa19c79f','unexpected 10k input pack')
 for f in ('export.tar.gz','train-games.tar.gz'):
  require(sha(a.input/f)==report['archives'][f],'archive SHA mismatch '+f)
 reserve=a.input/'sealed-reserve-lines.uci'; require(sha(reserve)==report['reserve_sha256'],'reserve hash mismatch')
 original=a.input/'pack-10k'; require(sha(original/'manifest.json')==report['pack_sha256'],'pack SHA mismatch')
 orig_summary=pk.verify_pack(original); require(orig_summary['rows']==report['rows'],'report row mismatch')
 unpack(a.input/'export.tar.gz',a.scratch/'exp'); export=a.scratch/'exp'/'export'
 unpack(a.input/'train-games.tar.gz',a.scratch/'games'); games=a.scratch/'games'/'train_games'/'games'
 nd.verify_dataset(export)
 em=read(export/'manifest.json'); pm=read(original/'manifest.json')
 require(pm['source_manifest_sha256']==sha(export/'manifest.json'),'pack/export mismatch')
 require(em['source_config']['source_commit']==COMMIT,'export commit mismatch')
 require(em['export']['opening_exclusion_sha256']==sha(reserve),'reserve exclusion hash mismatch')
 require(em['source_config'].get('eval_file_sha256') is None,'unexpected NNUE teacher config')
 require(sha(a.engine)==em['source_config']['engine_sha256'],'teacher must be exact source candidate binary, not a different build')
 # Match exact packing order and every byte, including positions dropped by network dedup.
 reserved_boards=[]; reserve_keys=set(); reference_candidates=[]
 def key(b):return pk.network_key(pk.pack_board(b,0,255,0))
 def symmetry_keys(b):
  return {key(q) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 for gi,line in enumerate(reserve.read_text().splitlines()):
  b=chess.Board(); reserve_keys.update(symmetry_keys(b)); choices=[]
  for ply,m in enumerate(line.split(),1):
   b.push_uci(m);reserve_keys.update(symmetry_keys(b))
   if ply>=15 and ply%5==0 and b.is_valid() and not b.is_check() and not b.is_game_over():
    choices.append((gi,ply,b.copy(stack=True)))
  reserved_boards.append(choices)
 require(len(reserved_boards)==report['reserve_games'],'reserve count mismatch')
 # Rebuild a filtered export from the verified originals; every duplicate
 # of a reserve-network key is removed too, before repacking. Validate the
 # original's exact bytes independently; preserve row order and split.
 old_original=original; old_pm=pm; old_export=export
 corrected_export=a.scratch/'corrected-export'; corrected_export.mkdir()
 candidates=[]; allkeys=set(); seen=set(); overlaps=0; replayed=Counter(); kept=Counter()
 phase_counts=Counter(); excluded=[]; accepted_excluded=Counter(); export_excluded=Counter(); file_counts={}
 files=sorted(em['files'],key=lambda x:0 if x['file'].startswith('validation-') else 1)
 for file in files:
  name=file['file']; split=name.split('-')[0]; shard=Path(name).stem+'.btd'; pos=0; newpos=0
  dest=corrected_export/name; nrows=0
  with (old_export/name).open() as f,(old_original/shard).open('rb') as packed,dest.open('w') as dst:
   for line in f:
    r=json.loads(line); b=chess.Board(r['fen']); require(b.is_valid(),'invalid candidate FEN')
    record=pk.pack_board(b,r['score_cp'],pk.wdl_of(r['result_stm']),r['game_index']); k=pk.network_key(record)
    hit=k in reserve_keys; accepted=k not in seen
    if hit:
     export_excluded[split]+=1
     excluded.append({'position_id':r['position_id'],'game_index':r['game_index'],'ply':r['ply'],'shard':name,'split':split,'accepted_in_original_pack':accepted,'old_pack_offset':pos if accepted else None,'network_key':k.hex(),'reason':'fresh reserve network key or symmetry'})
    else:
     dst.write(line);nrows+=1;phase_counts[f"{split}:{r['phase']}"]+=1
    if not accepted:continue
    seen.add(k)
    require(packed.read(32)==record,'packed row mismatch '+name)
    pos+=32;replayed[split]+=1
    if hit:
     overlaps+=1;accepted_excluded[split]+=1;continue
    allkeys.add(k);kept[split]+=1
    if split=='train' and len(list(b.legal_moves))>=3 and not b.is_check() and not b.is_game_over():
     r.update(shard=shard,offset=newpos,network_key=k.hex(),stratum=(r['phase'],str(min(3,abs(r['score_cp'])//250))))
     candidates.append(r)
    newpos+=32
   require(not packed.read(1),'extra packed rows')
  file_counts[name]=nrows
 require(dict(replayed)==old_pm['rows'],'replayed pack mismatch')
 require(all(kept[s]+accepted_excluded[s]==old_pm['rows'][s] for s in ('train','validation')),'exclusion accounting mismatch')
 new_em=json.loads(json.dumps(em));new_em['phase_counts']=dict(phase_counts)
 new_em['filters']['fresh_reserve_network_symmetry']=new_em['filters'].get('fresh_reserve_network_symmetry',0)+len(excluded)
 for f in new_em['files']:
  f.update(rows=file_counts[f['file']],sha256=sha(corrected_export/f['file']))
 new_em['correction']={'original_export_manifest_sha256':sha(old_export/'manifest.json'),'fresh_reserve_sha256':sha(reserve),'method':'remove network-key and all horizontal/vertical-mirror matches; preserve all other rows in original order','export_excluded':dict(export_excluded),'accepted_pack_excluded':dict(accepted_excluded)}
 write(corrected_export/'manifest.json',new_em)
 nd.verify_dataset(corrected_export)
 original=a.output/'pack-corrected-base';pk.pack(corrected_export,original);pm=read(original/'manifest.json');pk.verify_pack(original)
 require(pm['rows']==dict(kept),'corrected pack row count mismatch')
 # Strong byte-for-byte proof: repacked result is exactly original pack minus
 # forbidden records, without a new row, changed score, split or ordering.
 for f in old_pm['files']:
  before=(old_original/f['file']).read_bytes();after=(original/f['file']).read_bytes()
  filtered=filter_record_bytes(before,pk.network_key,reserve_keys)
  require(after==filtered,'corrected pack differs beyond exclusion '+f['file'])
  require(not any(pk.network_key(after[i:i+32]) in reserve_keys for i in range(0,len(after),32)),'post-correction reserve overlap')
 require(allkeys.isdisjoint(reserve_keys),'corrected replay overlap')
 write(a.output/'RESERVE_EXCLUSIONS.json',excluded)
 correction={'status':'TECHNICAL_CANDIDATE_ONLY','input_report_sha256':sha(a.input/'CANDIDATE_REPORT.json'),'original_pack_manifest_sha256':report['pack_sha256'],'original_pack_rows':old_pm['rows'],'reported_original_export_overlap':report['reserve_exact_or_mirror_hits'],'fresh_excluded_export_rows':dict(export_excluded),'fresh_excluded_accepted_pack_rows':dict(accepted_excluded),'fresh_excluded_total_accepted':overlaps,'corrected_pack_rows':pm['rows'],'corrected_pack_manifest_sha256':sha(original/'manifest.json'),'corrected_export_manifest_sha256':sha(corrected_export/'manifest.json'),'post_correction_network_symmetry_hits':0,'exact_filtered_pack_byte_parity':True,'legacy_holdout_check':'PENDING older local exclusion manifests','train_authorization':False,'exclusions_sha256':sha(a.output/'RESERVE_EXCLUSIONS.json')}
 write(a.output/'CORRECTION_REPORT.json',correction)
 with tarfile.open(a.output/'corrected-export.tar.gz','w:gz') as archive:archive.add(corrected_export,arcname='corrected-export')
 print('CORRECTION_REPORT',json.dumps(correction),flush=True)
 # Keep original source export manifest for historical game SHA/FEN provenance.
 require(len(candidates)>=a.scout,'insufficient training candidates')
 # Preselect 200k-reference sample independently of scout outcomes, from reserve games only.
 rng=random.Random(a.seed); rng.shuffle(reserved_boards); ref_items=[]; seen_ref=set()
 for n in range(3):
  for choices in reserved_boards:
   if len(ref_items)>=a.reference:break
   rng.shuffle(choices)
   while choices:
    gi,ply,b=choices.pop(); k=key(b)
    if symmetry_keys(b)&seen_ref or symmetry_keys(b)&allkeys:continue
    seen_ref.update(symmetry_keys(b)); ref_items.append((f'reserve-{gi}-{ply}',b));break
 require(len(ref_items)==a.reference,'insufficient reserve positions')
 reference_dir=a.output/'REFERENCE_ONLY'; reference_dir.mkdir()
 write(reference_dir/'REFERENCE_SELECTION.json', [{'id':k,'fen':b.fen(),'history_uci':[m.uci() for m in b.move_stack]} for k,b in ref_items])
 # Note: separate reference file; never use its results for candidate selection.
 groups=defaultdict(list)
 for r in candidates:groups[tuple(r['stratum'])].append(r)
 scout_quota=budget_strata(groups,a.scout); selected=[]
 for k in sorted(groups):selected.extend(rng.sample(groups[k],scout_quota[k]))
 # Reconstruct the genuine game history at each selected ply using source game provenance.
 game_cache={}
 for r in selected:
  gi=r['game_index']
  if gi not in game_cache:
   f=games/f'{gi:09d}.json'; require(sha(f)==em['games'][gi]['sha256'],'source game SHA mismatch')
   game_cache[gi]=read(f)
  b=chess.Board()
  for move in game_cache[gi]['moves'][:r['ply']]:b.push_uci(move)
  require(b.fen()==r['fen'] and nd.position_id(b)==r['position_id'],'FEN/history mismatch')
  r['_board']=b
 # Direct UCI using python-chess, option snapshot and fresh game for each analysis.
 # Blackthink's source publishes only *completed* root iterations after aspiration succeeds;
 # require final exact CP info, legal moves, PV agrees with actual bestmove, and quiet bestmove.
 # Last info nodes count refers to completed iteration, not aborted next iteration.
 def search_worker(items,nodes):
  results=[]
  with chess.engine.SimpleEngine.popen_uci(str(a.engine.resolve()),timeout=30) as e:
   require('blackthink' in e.id.get('name','').lower(),'teacher engine identity')
   require(e.options['EvalFile'].default in ('','<empty>',None),'unexpected default EvalFile')
   e.configure({'Threads':1,'Hash':16})
   for ident,b in items:
    require(time.monotonic()-t0<a.max_seconds,'hard wall-time budget expired')
    st=time.monotonic()
    r=e.play(b,chess.engine.Limit(nodes=nodes),game=object(),info=chess.engine.INFO_ALL)
    inf=r.info; sc=inf.get('score'); cp=sc.pov(b.turn).score() if sc is not None else None
    pv=inf.get('pv') or []; reason=None
    if not r.move or r.move not in b.legal_moves or not pv or pv[0]!=r.move or inf.get('depth',0)<1:reason='invalid_or_unmatched_move_depth'
    elif inf.get('lowerbound') or inf.get('upperbound'):reason='bounded_score'
    elif cp is None:reason='mate_or_missing_score'
    elif abs(cp)>em['export']['max_cp']:reason='outside_existing_cp_filter'
    elif b.is_capture(r.move) or r.move.promotion:reason='tactical_move_outside_existing_filter'
    reported=inf.get('nodes',0)
    if not isinstance(reported,int) or reported<=0:reason='missing_node_info'
    results.append({'id':ident,'cp':cp if reason is None else None,'move':r.move.uci() if r.move else None,'depth':inf.get('depth'), 'completed_iteration_nodes':reported,'nominal_node_cap':nodes,'elapsed_s':time.monotonic()-st,'rejected':reason})
  return results
 def batch(items,nodes,name):
  t=time.monotonic()
  with cf.ThreadPoolExecutor(max_workers=a.workers) as pool:
   arr=list(pool.map(lambda chunk:search_worker(chunk,nodes),[items[i::a.workers] for i in range(a.workers)]))
  rows=[r for part in arr for r in part]
  require(len(rows)==len(items) and len({r['id'] for r in rows})==len(rows),'incomplete results')
  dst=(reference_dir if name.startswith('REFERENCE_ONLY') else a.output)/(name+'.jsonl')
  with dst.open('w') as f:
   for r in rows:f.write(json.dumps(r,separators=(',',':'))+'\n')
  rec={'rows':len(rows),'nominal_nodes':nodes*len(rows),'reported_completed_iteration_nodes':sum(r['completed_iteration_nodes'] for r in rows),'wall_s':time.monotonic()-t,'worker_s':sum(r['elapsed_s'] for r in rows),'rejection_counts':dict(Counter(r['rejected'] or 'accepted' for r in rows)),'sha256':sha(dst)}
  print(name,rec,flush=True)
  return {r['id']:r for r in rows},rec
 items=[(r['position_id'],r['_board']) for r in selected]
 base={r['position_id']:r for r in selected}; require(len(base)==len(selected),'duplicate position IDs')
 s,sr=batch(items,SCOUT,'scout2500'); m,mr=batch(items,MID,'common10000')
 # Random and adaptive select same count per same stratum. 25% random exploration
 # of each adaptive quota, remainder instability based on score and bestmove change.
 strata=defaultdict(list)
 for r in selected:strata[tuple(r['stratum'])].append(r['position_id'])
 quotas=budget_strata(strata,a.deep); rpick=[]; apick=[]
 def rank(pid):
  u,v=s[pid],m[pid]
  if u['cp'] is None or v['cp'] is None:return -1
  return abs(u['cp']-v['cp'])+50*(u['move']!=v['move'])
 for k in sorted(strata):
  g=strata[k]; n=quotas[k]; rpick.extend(rng.sample(g,n))
  random_n=(n+3)//4; explore=rng.sample(g,random_n); rest=set(g)-set(explore)
  apick.extend(explore+sorted(rest,key=lambda x:(-rank(x),x))[:n-random_n])
 require(len(rpick)==len(apick)==a.deep,'deep sample counts mismatch')
 # Intentionally run both arms independently even where selections overlap, to
 # account per-arm raw CPU cost, not share one arm's compute with the other.
 # Common scout is a shared fixed expense; account it in BOTH hypothetical arms.
 r,rr=batch([(x,base[x]['_board']) for x in rpick],DEEP,'random40000')
 z,zr=batch([(x,base[x]['_board']) for x in apick],DEEP,'adaptive40000')
 require(rr['nominal_nodes']==zr['nominal_nodes'],' unequal nominal arm cost')
 ref,fr=batch(ref_items,REF,'REFERENCE_ONLY_200000')
 def make_pack(name,deeps):
  path=a.output/name; shutil.copytree(original,path)
  changes=Counter(); fallback=Counter(); new_manifest=read(path/'manifest.json'); patches=defaultdict(list)
  for ident,row in base.items():
   cp=m[ident]['cp']
   if cp is None: fallback['common_invalid']+=1; cp=row['score_cp']
   if ident in deeps:
    d=deeps[ident]
    if d['cp'] is not None: cp=d['cp']
    else: fallback['deep_invalid']+=1
   if cp!=row['score_cp']:
    patches[row['shard']].append((row['offset'],row['score_cp'],cp));changes[row['shard']]+=1
  for entry in new_manifest['files']:
   file=path/entry['file']
   with file.open('r+b') as out:
    for offset,old,new in patches[entry['file']]:
     out.seek(offset+24); require(struct.unpack('<h',out.read(2))[0]==old,'original label mismatch')
     out.seek(offset+24);out.write(struct.pack('<h',new))
   entry['sha256']=sha(file)
   # Audit every byte except precisely score field in selected rows.
   original_bytes=(original/entry['file']).read_bytes(); updated=file.read_bytes(); allowed={i for i,_,_ in patches[entry['file']]}
   for off in range(0,len(original_bytes),32):
    require(original_bytes[off:off+24]==updated[off:off+24] and original_bytes[off+26:off+32]==updated[off+26:off+32],'non-score mutation')
    if original_bytes[off+24:off+26]!=updated[off+24:off+26]:require(off in allowed and entry['split']=='train','unapproved score mutation')
  new_manifest['label_source']='classical_relabel_experiment'; new_manifest['relabel']={'original_pack_manifest_sha256':report['pack_sha256'],'corrected_base_pack_manifest_sha256':sha(original/'manifest.json'),'teacher_binary_sha256':sha(a.engine),'source_commit':COMMIT,'experiment':name,'seed':a.seed,'fallback':dict(fallback)}
  write(path/'manifest.json',new_manifest); summary=pk.verify_pack(path);require(summary['rows']==pm['rows'],'row counts changed')
  return {'path':name,'manifest_sha256':sha(path/'manifest.json'),'rows':summary['rows'],'changed_scores':sum(changes.values()),'fallback':dict(fallback)}
 # Store identity and intended label assignment, not holdout positions, in training receipt.
 membership=[]
 for ident,row in sorted(base.items()):
  membership.append({'id':ident,'game_index':row['game_index'],'ply':row['ply'],'shard':row['shard'],'offset':row['offset'],'network_key':row['network_key'],'stratum':row['stratum'],'original_cp':row['score_cp'],'scout_cp':s[ident]['cp'],'common_cp':m[ident]['cp'],'random_selected':ident in r,'adaptive_selected':ident in z,'random_cp':r.get(ident,{}).get('cp'),'adaptive_cp':z.get(ident,{}).get('cp')})
 write(a.output/'MATCHED_POSITION_IDS.json',membership)
 packs=[make_pack('pack-common10k',{}),make_pack('pack-random40k',r),make_pack('pack-adaptive40k',z)]
 result={'status':'TECHNICAL_CANDIDATES_ONLY','experiment_id':'BT-KAGGLE-20261223-RELABEL-1','teacher':'classical Blackthink; not champion','source_commit':COMMIT,'source_manifest_sha256':sha(a.source/'SOURCE_MANIFEST.json'),'teacher_binary_sha256':sha(a.engine),'input_report_sha256':sha(a.input/'CANDIDATE_REPORT.json'),'original_pack_manifest_sha256':report['pack_sha256'],'seed':a.seed,'rows_original':old_pm['rows'],'rows_corrected':pm['rows'],'excluded_accepted_reserve_hits':overlaps,'reserve_network_symmetry_hits':0,'correction_report_sha256':sha(a.output/'CORRECTION_REPORT.json'),'legacy_holdout_check':'PENDING older local exclusion manifests; no all-history clearance','train_authorization':False,'population':len(candidates),'pack_replayed_rows':dict(replayed),'scout_size':len(items),'deep_per_arm':a.deep,'nominal_nodes_per_arm':sr['nominal_nodes']+mr['nominal_nodes']+rr['nominal_nodes'],'reused_common_label_cost_included_in_each_arm':True,'actual_nodes_warning':'UCI only reports last completed iteration; true total unmeasured, nominal node caps matched. Compare wall and worker seconds.','quota_by_stratum':{str(k):v for k,v in quotas.items()},'overlap_deep_selections':len(set(rpick)&set(apick)),'measurements':{'scout':sr,'10k':mr,'random40k':rr,'adaptive40k':zr,'reference200k':fr},'packs':packs,'matched_ids_sha256':sha(a.output/'MATCHED_POSITION_IDS.json'),'reference_selection_sha256':sha(reference_dir/'REFERENCE_SELECTION.json'),'elapsed_s':time.monotonic()-t0,'reference_status':'reserve only; not training, no independent 200k reference quality proof for candidate positions; no Elo proof'}
 write(a.output/'RELABEL_REPORT.json',result);print('RELABEL_REPORT',json.dumps(result),flush=True)
if __name__=='__main__':main()
