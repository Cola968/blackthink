#!/usr/bin/env python3
"""CPU-only aggregate comparison, reserve only; no training artifacts."""
import concurrent.futures as cf, hashlib, json, math, os, re, resource, shutil, statistics as st, subprocess, sys, tarfile, tempfile, time
from collections import Counter
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
ENGINE='81a3447776aee0b1e0bba18cc981d71ff0cc5a92aec5f750544e85c08a975ded'
ORIGINAL='27d6e0f635a9ce100c30e725f95d55b25167223f8e4adc8d98e010ffaa19c79f'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
PACKS={'pack-common10k':'f24a9d879337a6541189672911d1fe681747f9d83ceeb620b688642127061bbf','pack-random40k':'62cc1d94f8dd3cbc5660f614bdd00efcdfddef33961fdb890fa310be8f89daba','pack-adaptive40k':'23cd252827d24e1f0c7d7fe698aed45fce8b814a1874587aa02fda1431a4519d'}
COUNTS={'train':197613,'validation':22489}
DEPTHS=(2500,10000,40000)
def need(x,msg):
 if not x: raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def valid(r):return r['rejected'] is None and type(r['cp']) is int
def cls(cp,band):return -1 if cp < -band else 1 if cp > band else 0
def stats(ids,r,t):
 if not ids:return {'paired':0}
 err=[t[i]['cp']-r[i]['cp'] for i in ids]
 return {'paired':len(ids),'mae_cp':st.mean(abs(e) for e in err),'rmse_cp':math.sqrt(st.mean(e*e for e in err)),'mean_bias_cp':st.mean(err),'median_abs_error_cp':st.median(abs(e) for e in err),'sign_class_disagreements':sum(cls(t[i]['cp'],0)!=cls(r[i]['cp'],0) for i in ids),'wdl_proxy_50cp_disagreements':sum(cls(t[i]['cp'],50)!=cls(r[i]['cp'],50) for i in ids),'bestmove_disagreements':sum(t[i]['move']!=r[i]['move'] for i in ids)}
def compare(ref,arms):
 ids=set(ref); good_ref={i for i in ids if valid(ref[i])}
 need(all(set(x)==ids for x in arms.values()),'paired IDs mismatch')
 common=sorted(good_ref.intersection(*[{i for i in ids if valid(x[i])} for x in arms.values()]))
 return {'reference_accepted':len(good_ref),'selected_total':len(ids),'common_valid_all_depths':len(common),'per_depth':{str(d):{'accepted_total':sum(valid(v) for v in x.values()),'rejection_counts':dict(Counter(v['rejected'] or 'accepted' for v in x.values())),'coverage_on_valid_reference':sum(valid(x[i]) for i in good_ref),'pairwise_valid':stats(sorted(i for i in good_ref if valid(x[i])),ref,x),'common_valid':stats(common,ref,x)} for d,x in arms.items()}}
def main():
 import chess,chess.engine
 start=time.monotonic(); deadline=start+420
 need(not Path('/dev/nvidia0').exists(),'CPU only')
 root=Path('/kaggle/input')
 old_reports=list(root.rglob('CANDIDATE_REPORT.json')); new_reports=list(root.rglob('RELABEL_REPORT.json'))
 need(len(old_reports)==len(new_reports)==1,'attach exact original 10k and relabel v2 outputs')
 old=old_reports[0].parent; rel=new_reports[0].parent
 source=sorted({p.parent for p in root.rglob('SOURCE_MANIFEST.json') if sha(p)==SOURCE},key=str)
 need(source,'attach pinned private source')
 src=None
 # The same immutable manifest may be present in more than one attached input.
 # Choose the first complete, byte-verified source tree; no relaxation of the pin.
 for candidate in source:
  manifest=read(candidate/'SOURCE_MANIFEST.json')
  need(manifest['ref']==C,'source commit mismatch')
  if all((candidate/f).is_file() and sha(candidate/f)==h for f,h in manifest['sha256'].items()):
   src=candidate;break
 need(src is not None,'no complete byte-verified pinned source tree')
 sys.path.insert(0,str(src/'tools'));import nnue_pack as pk
 r=read(rel/'RELABEL_REPORT.json'); c=read(rel/'CORRECTION_REPORT.json'); o=read(old/'CANDIDATE_REPORT.json')
 need(r['source_commit']==o['source_commit']==C and r['source_manifest_sha256']==SOURCE,'source receipt mismatch')
 need(r['teacher_binary_sha256']==sha(old/'blackthink')==ENGINE,'exact archived teacher mismatch')
 need(r['original_pack_manifest_sha256']==o['pack_sha256']==ORIGINAL,'original pack identity mismatch')
 need(r['input_report_sha256']==sha(old/'CANDIDATE_REPORT.json') and r['correction_report_sha256']==sha(rel/'CORRECTION_REPORT.json'),'receipt integrity mismatch')
 need(r['rows_corrected']==c['corrected_pack_rows']==COUNTS and r['excluded_accepted_reserve_hits']==62 and c['post_correction_network_symmetry_hits']==r['reserve_network_symmetry_hits']==0 and c['exact_filtered_pack_byte_parity'] is True,'correction receipt mismatch')
 need(r['train_authorization'] is False and c['train_authorization'] is False,'unexpected authorization')
 need(c['corrected_pack_manifest_sha256']==BASE,'base identity mismatch')
 need({p['path']:p['manifest_sha256'] for p in r['packs']}==PACKS,'arm identity mismatch')
 need(sha(rel/'RESERVE_EXCLUSIONS.json')==c['exclusions_sha256']=='fff32a680aee4c984b393d807df17ec9769a487c4d390e192690cb84418111c5','exclusion receipt mismatch')
 reserve=old/'sealed-reserve-lines.uci';need(sha(reserve)==o['reserve_sha256'],'sealed reserve mismatch')
 # Read only one manifest; no extraction of data or model artifacts.
 with tarfile.open(rel/'corrected-export.tar.gz','r:gz') as t:
  f=t.getmember('corrected-export/manifest.json');need(f.isfile() and f.size<20_000_000,'invalid manifest')
  b=t.extractfile(f).read()
 need(digest(b)==c['corrected_export_manifest_sha256']=='92a5941900be9a36b1200d5e280429a0c84e3832176a321b452f2495f57fb0ef','corrected export manifest mismatch')
 em=json.loads(b);need(em['source_config']['engine_sha256']==ENGINE and em['source_config'].get('eval_file_sha256') is None,'unexpected teacher config')
 need(em['export']['opening_exclusion_sha256']==sha(reserve),'reserve export mismatch')
 maxcp=em['export']['max_cp']; need(type(maxcp) is int and maxcp>0,'bad CP filter')
 refdir=rel/'REFERENCE_ONLY'; selection=refdir/'REFERENCE_SELECTION.json'; results=refdir/'REFERENCE_ONLY_200000.jsonl'
 need(sha(selection)==r['reference_selection_sha256'] and sha(results)==r['measurements']['reference200k']['sha256'],'reference receipt mismatch')
 rows=read(selection); rr=[json.loads(line) for line in results.read_text().splitlines()];ref={x['id']:x for x in rr}
 need(len(rows)==len(rr)==len(ref)==128 and sum(valid(x) for x in rr)==72,'reference coverage differs from verified v2')
 need({x['id'] for x in rows}==set(ref) and len({x['id'] for x in rows})==128,'reference selection IDs mismatch')
 need(all(x['nominal_node_cap']==200000 for x in rr),'reference search cap mismatch')
 lines=[line.split() for line in reserve.read_text().splitlines()];need(len(lines)==o['reserve_games'],'reserve count')
 def keys(b):return {pk.network_key(pk.pack_board(q,0,255,0)) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 all_reserve=set()
 for line in lines:
  b=chess.Board();all_reserve.update(keys(b))
  for move in line:b.push_uci(move);all_reserve.update(keys(b))
 selected=set(); items=[]
 for x in rows:
  ident=x['id'];m=re.fullmatch(r'reserve-(\d+)-(\d+)',ident);need(m is not None,'bad selection ID')
  gi,ply=map(int,m.groups());need(0<=gi<len(lines) and 15<=ply<=len(lines[gi]) and ply%5==0,'bad selection provenance')
  need(x['history_uci']==lines[gi][:ply],'selection not original reserve history')
  b=chess.Board()
  for move in x['history_uci']:b.push_uci(move)
  need(b.is_valid() and not b.is_check() and not b.is_game_over() and b.fen()==x['fen'],'reference board identity mismatch')
  k=keys(b);need(not selected.intersection(k) and k.issubset(all_reserve),'duplicate/invalid reference identity');selected.update(k)
  if valid(ref[ident]):need(abs(ref[ident]['cp'])<=maxcp and chess.Move.from_uci(ref[ident]['move']) in b.legal_moves,'invalid accepted reference label')
  items.append((ident,b))
 # Recheck the entire corrected pack plus all three relabel arms against the sealed reserve network keys.
 for name,h in {'pack-corrected-base':BASE,**PACKS}.items():
  p=rel/name;need(sha(p/'manifest.json')==h,'pack manifest hash mismatch')
  need(pk.verify_pack(p)['rows']==COUNTS,'pack verification mismatch')
  for f in read(p/'manifest.json')['files']:
   data=(p/f['file']).read_bytes();need(len(data)%32==0 and sha(p/f['file'])==f['sha256'],'pack bytes mismatch')
   need(not any(pk.network_key(data[i:i+32]) in all_reserve for i in range(0,len(data),32)),'reserve leakage into candidate')
 workers=min(4,len(os.sched_getaffinity(0)));need(workers>=1,'workers')
 with tempfile.TemporaryDirectory(prefix='BT-reserve-eval-',dir='/kaggle/temp') as tmp:
  exe=Path(tmp)/'engine';shutil.copyfile(old/'blackthink',exe);exe.chmod(0o700);need(sha(exe)==ENGINE,'copied binary mismatch')
  def worker(chunk,nodes):
   out={}
   with chess.engine.SimpleEngine.popen_uci(str(exe),timeout=15) as e:
    need('blackthink' in e.id.get('name','').lower() and e.options['EvalFile'].default in ('','<empty>',None),'wrong teacher')
    e.configure({'Threads':1,'Hash':16})
    for ident,b in chunk:
     need(time.monotonic()<deadline,'CPU study time limit')
     t0=time.monotonic(); play=e.play(b,chess.engine.Limit(nodes=nodes),game=object(),info=chess.engine.INFO_ALL)
     info=play.info;score=info.get('score');cp=score.pov(b.turn).score() if score is not None else None
     pv=info.get('pv') or []; reason=None
     if not play.move or play.move not in b.legal_moves or not pv or pv[0]!=play.move or info.get('depth',0)<1:reason='invalid_or_unmatched_move_depth'
     elif info.get('lowerbound') or info.get('upperbound'):reason='bounded_score'
     elif cp is None:reason='mate_or_missing_score'
     elif abs(cp)>maxcp:reason='outside_existing_cp_filter'
     elif b.is_capture(play.move) or play.move.promotion:reason='tactical_move_outside_existing_filter'
     n=info.get('nodes',0)
     if type(n) is not int or n<=0:reason='missing_node_info';n=0
     out[ident]={'cp':cp if reason is None else None,'move':play.move.uci() if play.move else None,'rejected':reason,'nodes':n,'elapsed':time.monotonic()-t0}
   return out
  arms={};measure={}
  for d in DEPTHS:
   t0=time.monotonic(); u0=resource.getrusage(resource.RUSAGE_CHILDREN)
   with cf.ThreadPoolExecutor(max_workers=workers) as pool:
    chunks=list(pool.map(lambda chunk:worker(chunk,d),[items[k::workers] for k in range(workers)]))
   a={i:v for x in chunks for i,v in x.items()};need(set(a)==set(ref),'incomplete measurements');arms[d]=a
   u=resource.getrusage(resource.RUSAGE_CHILDREN)
   measure[str(d)]={'nominal_nodes':d*len(a),'completed_iteration_nodes':sum(x['nodes'] for x in a.values()),'wall_seconds':time.monotonic()-t0,'summed_worker_seconds':sum(x['elapsed'] for x in a.values()),'child_cpu_seconds':u.ru_utime+u.ru_stime-u0.ru_utime-u0.ru_stime}
 metrics=compare(ref,arms)
 result={'status':'DESCRIPTIVE_RESERVE_ONLY','train_authorization':False,'legacy_holdout_check':'PENDING','no_elo_claim':True,'source_commit':C,'teacher_binary_sha256':ENGINE,'rel_report_sha256':sha(rel/'RELABEL_REPORT.json'),'reference_selection_sha256':sha(selection),'reference_labels_sha256':sha(results),'all_candidate_pack_reserve_hits':0,'workers':workers,'max_cp':maxcp,'measurements':measure,'prior_reference_measurement':r['measurements']['reference200k'],'metrics':metrics,'elapsed_seconds':time.monotonic()-start,'limitations':['Same classical teacher 200k reference, not ground truth or champion.','Only nonmate exact quiet accepted labels; reference coverage 72/128, selection bias substantial.','50cp ternary classes are descriptive score bands, not calibrated WDL probabilities.','Common complete-case set compares identical positions; pairwise subset counts differ.','UCI nodes are completed-iteration counts, not actual cumulative cost; child CPU and wall measured directly.','No reserve positions or per-position results exported, no use for training or tuning.']}
 path=Path('/kaggle/working/BT-REFERENCE-COMPARISON.json');need(not path.exists(),'refusing overwrite')
 path.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2,sort_keys=True),flush=True)
if __name__=='__main__':main()
