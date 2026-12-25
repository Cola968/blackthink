#!/usr/bin/env python3
"""E094 4-panel paired fixed20k runner and independent full path validator.
Only after gated frozen panels and exact reviewed root match lease. No time-based claim.
"""
import argparse,collections,concurrent.futures,csv,json,math,os,random,signal,statistics,subprocess,threading,time
from pathlib import Path
import e094_paired_panels as e
import label_v3 as l
RUN='AG05-E094-INDEPENDENT-PAIRED20K-20261225';WORKERS=4;CAP=64*1024**2

def summarize(records,ids):
 if not ids:return dict(pairs=0,games=0,gate=False)
 rs=[q for q in records if q['pair']in ids];by=collections.defaultdict(list)
 for q in rs:by[q['pair']].append(q['score'])
 l.need(set(by)==set(ids)and all(len(q)==2 for q in by.values()),'paired completeness')
 lo=[sum(x if x is not None else 0 for x in by[i])/2 for i in ids];hi=[sum(x if x is not None else 1 for x in by[i])/2 for i in ids];rng=random.Random(2600647001);lower=[];upper=[]
 for _ in range(5000):
  ix=rng.choices(range(len(ids)),k=len(ids));lower.append(statistics.mean(lo[i]for i in ix));upper.append(statistics.mean(hi[i]for i in ix))
 lower.sort();upper.sort();ci=[lower[125],upper[4874]];mid=(statistics.mean(lo)+statistics.mean(hi))/2;elo=lambda x:400*math.log10(x/(1-x))if 0<x<1 else None
 return dict(pairs=len(ids),games=len(rs),wdl=[sum(q['score']==x for q in rs)for x in (1,.5,0)],caps=sum(q['score']is None for q in rs),score_lower=statistics.mean(lo),score_upper=statistics.mean(hi),score_mid_descriptive=mid,paired_bootstrap95=ci,elo_equivalent_mid_descriptive=elo(mid),elo_equivalent_conservative95=[elo(ci[0]),elo(ci[1])],gate=len(ids)>=32 and ci[0]>.5)

def validate_game(g,rows,opening,digest,known):
 import chess
 pair=int(g['pair']);cw={'white':True,'black':False}[g['candidate_color']];b=chess.Board();keys=set();path=[]
 l.need(g['opening']==' '.join(opening['moves_uci'])and g['opening_fen']==opening['fen'],'exact paired opening mismatch')
 for p,u in enumerate(opening['moves_uci'],1):b.push_uci(u);path.append(u);keys.add(digest(b))if p>=10 else None
 l.need(b.fen(en_passant='fen')==opening['fen']and not any(known(k)for k in keys),'frozen opening previous-path overlap')
 l.need(len(rows)==int(g['plies']) and len(rows)<=300,'actual move record count');nodes=[0,0];over=0;hit=False
 for ply,r in enumerate(rows):
  l.need(int(r['pair'])==pair and int(r['candidate_color'])==int(not cw)and int(r['ply'])==ply and r['fen']==b.fen(en_passant='fen')and int(r['candidate'])==int(b.turn==cw),'move identity/state/candidate turn')
  l.need(not b.is_game_over(claim_draw=False)and not b.is_fifty_moves()and not b.is_repetition(3),'game continued after terminal');k=digest(b);keys.add(k);hit=hit or known(k);n=int(r['nodes']);l.need(n>0 and int(r['depth'])>=0,'actual node telemetry');nodes[int(b.turn==cw)]+=n;over=max(over,n-e.MATCH_NODES);b.push_uci(r['move']);path.append(r['move'])
 k=digest(b);keys.add(k);hit=hit or known(k);l.need(nodes==[int(g['control_nodes']),int(g['candidate_nodes'])]and over==int(g['max_node_overrun']),'actual node totals/overrun')
 term=g['termination'];score=None
 if term=='mate':l.need(b.is_checkmate(),'mate state');score=float(b.turn!=cw)
 elif term=='stalemate':l.need(b.is_stalemate(),'stalemate state');score=.5
 elif term=='insufficient':l.need(b.is_insufficient_material(),'material state');score=.5
 elif term=='50move':l.need(b.is_fifty_moves(),'50 move state');score=.5
 elif term=='threefold':l.need(b.is_repetition(3),'threefold state');score=.5
 elif term=='cap':l.need(len(rows)==300 and not b.is_game_over()and not b.is_fifty_moves()and not b.is_repetition(3),'cap state')
 else:raise ValueError('unknown termination '+term)
 l.need(g['result_candidate']=='*'if score is None else float(g['result_candidate'])==score,'result mismatch');return dict(pair=pair,color='white'if cw else 'black',score=score,term=term,nodes=nodes,overrun=over,known_hit=hit,keys=keys,path=l.h(l.canon(path)),plies=len(rows))

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('plan','execute','verify'),required=True);p.add_argument('--panel-receipt',type=Path,required=True);p.add_argument('--panel-receipt-sha',required=True);p.add_argument('--dev-gate',type=Path,required=True);p.add_argument('--dev-gate-sha',required=True);p.add_argument('--dev-lease',type=Path,required=True);p.add_argument('--matched-plan-sha',required=True);p.add_argument('--r2-review',type=Path,required=True);p.add_argument('--r2-receipt',type=Path,required=True);p.add_argument('--r2-proof',type=Path,required=True);p.add_argument('--source-receipt',type=Path,required=True);p.add_argument('--review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);panels=root/'day25-expansion/E094-INDEPENDENT-PANELS';out=root/'day25-expansion/E094-INDEPENDENT-MATCHES';l.need(a.mode in ('plan','verify')or bool(a.lease),'separate root match lease required');e.check_dev(a.dev_gate,a.dev_gate_sha,a.matched_plan_sha)
 l.need(l.sha(a.panel_receipt)==a.panel_receipt_sha,'independent panel receipt SHA');pr=json.loads(a.panel_receipt.read_text());l.need(pr.get('independent_replay')is True and pr.get('status')=='PANEL_REVIEW_PENDING'and pr['run']==e.RUN and pr['matches_authorized']is False and pr['pairs']==256 and pr['games']==512 and pr['distinct_suffix_keys']==768 and pr['qualified_fixed_node_cap']==e.MATCH_NODES,'independently verified exact qualified panels required');contract=json.loads((panels/'CONTRACT.json').read_text());l.need(l.sha(panels/'CONTRACT.json')==pr['contract_sha256'] and contract['actual_dev_gate_sha256']==a.dev_gate_sha and contract['matched_plan_sha256']==a.matched_plan_sha,'panel contract binding')
 m,digest,known,proof=e.prior_exclusions(root,a.r2_review,a.r2_receipt,a.r2_proof,a.source_receipt);l.need(l.h(l.canon(proof))==pr['proof_sha256']==contract['exclusion_proof_sha256'],'prior exclusion scope changed')
 screen=root/'day25-expansion/fresh-pilot/screen';l.need(l.sha(screen)==e.SCREEN_BINARY_SHA and l.sha(root/'day25-expansion/fresh-pilot/screen.cpp')==e.SCREEN_SOURCE_SHA,'same exact engine harness')
 runroot=root/'day25-expansion/agent01-nnue/AG01-V3-MATCHED20K40K';gen13=root/'gen17-recovery/gen13-c0.bnn';l.need(l.sha(gen13)==l.GEN13,'same Gen13 baseline');nets={};bnns=[];exports=[]
 for seed in (79,83):
  for arm in (20000,40000):
   d=runroot/f'seed{seed}-teacher{arm}';b=d/'final-research.bnn';rp=d/'FINAL-EXPORT-RECEIPT.json';r=json.loads(rp.read_text());l.need(r['seed']==seed and r['arm']==arm and r['plan_sha256']==a.matched_plan_sha and r['file_sha256']==l.sha(b)and r['hidden']==512 and r['arch']==2 and r['bucket_scheme']==1 and r['fidelity_export_grid']['max_abs_cp']<=1.1 and r['engine_cross_check']['positions']==16 and r['engine_cross_check']['mismatches']==0 and not r['production_approved']and not r['champion_approved'],'exact final BNN export proof');nets[seed,arm]=b;bnns.append(l.sha(b));exports.append(l.sha(rp))
 dl=json.loads(a.dev_lease.read_text());l.need(dl['bnns']==bnns and dl['export_receipts']==exports and dl['plan_sha256']==a.matched_plan_sha,'exact dev-tested BNN hashes/receipts');panelrows={};seen=set();openinghash={}
 for panel in e.PANELS:
  pf=panels/(panel+'-openings.jsonl');rows=l.readj(pf);l.need(l.sha(pf)==pr['opening_sha256'][panel]and len(rows)==64 and [q['pair']for q in rows]==list(range(64))and all(q['panel']==panel for q in rows),'exact panel identity');panelrows[panel]=rows;keys={k for q in rows for k in q['suffix_keys']};l.need(len(keys)==192 and not keys&seen and not any(known(k)for k in keys),'panel overlap');seen.update(keys);tsv=panels/(panel+'-openings.tsv');l.need(tsv.read_text()==''.join(str(q['pair'])+'\t'+q['fen']+'\t'+' '.join(q['moves_uci'])+'\n'for q in rows),'exact screen TSV binding');openinghash[panel]=l.sha(tsv)
 expected=dict(schema='AG05_AG07_E094_INDEPENDENT_MATCH_REVIEW_V1',run=RUN,driver_sha256=l.sha(Path(__file__)),panel_receipt_sha256=a.panel_receipt_sha,dev_gate_sha256=a.dev_gate_sha,dev_lease_sha256=l.sha(a.dev_lease),matched_plan_sha256=a.matched_plan_sha,screen_binary_sha256=e.SCREEN_BINARY_SHA,screen_source_sha256=e.SCREEN_SOURCE_SHA,bnns=bnns,export_receipts=exports,gen13_sha256=l.GEN13,opening_tsv_sha256=openinghash,panels=list(e.PANELS),pairs_each=64,workers=WORKERS,node_cap=e.MATCH_NODES,threads=1,hash_mb=64,max_plies=300,matches_authorized=True,training_authorized=False,production_approved=False,champion_approved=False)
 if a.mode=='plan':print(json.dumps(dict(expected,matches_authorized=False),sort_keys=True));return
 l.need(a.review is not None and json.loads(a.review.read_text())==expected,'separate exact independent match review + root lease required');l.need(a.mode=='verify' or l.preflight(root)['ok'],'safe storage')
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 l.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.rglob('*')),'isolated/no pending path')
 def immutable(rel,buf):
  f=out/rel;l.need(not f.is_symlink(),'symlink')
  if f.exists():l.need(f.read_bytes()==buf,'immutable mismatch '+rel);return
  used=sum(q.stat().st_size for q in out.rglob('*')if q.is_file());l.need(a.mode=='execute'and used+len(buf)<=CAP and l.preflight(out,used,len(buf))['ok'],'cap/storage/write mode');f.parent.mkdir(exist_ok=True);tmp=f.with_name('.pending-'+f.name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  l.need(tmp.read_bytes()==buf,'write readback');os.link(tmp,f);tmp.unlink();fd=os.open(f.parent,os.O_RDONLY);os.fsync(fd);os.close(fd)
 immutable('CONTRACT.json',l.canon(dict(expected,review_sha256=l.sha(a.review),scope='four disjoint fixed-node paired 20k research screens; not official or timed Elo; all paired raw and strict path/overrun sensitivity, no replacements'))+b'\n');records={};workers_all={};t=time.monotonic()
 for panel in e.PANELS:
  d=out/panel;seed=int(panel[4:6]);base=nets[seed,20000]if panel.endswith('vs20')else gen13;cand=nets[seed,40000];panel_tsv=panels/(panel+'-openings.tsv');panelstart=panelrows[panel]
  if a.mode=='execute' and not d.exists():d.mkdir()
  l.need(d.is_dir()and not d.is_symlink(),'panel output isolation');active={};failed=threading.Event();lock=threading.Lock()
  def abort():
   failed.set()
   with lock:
    for x in active.values():
     try:os.killpg(x.pid,signal.SIGKILL)
     except ProcessLookupError:pass
  def worker(i):
   prefix=d/f'worker{i}';cmd=[str(screen),str(panel_tsv),str(base),str(cand),str(prefix),str(i),str(WORKERS)];receipt=d/f'worker{i}-RECEIPT.json';g=prefix.with_suffix('.games.tsv');mv=prefix.with_suffix('.moves.tsv');log=prefix.with_suffix('.log')
   if receipt.exists():
    z=json.loads(receipt.read_text());l.need(z['cmd']==cmd and z['exit']==0 and z['files']=={x.name:l.sha(x)for x in(g,mv,log)},'worker immutable receipt mismatch');return z
   l.need(a.mode=='execute' and time.monotonic()-t<7200 and not any(x.exists()for x in(g,mv,log)),'partial prior worker held; no restart');l.need(l.preflight(out,sum(q.stat().st_size for q in out.rglob('*')if q.is_file()),16*1024**2)['ok'],'worker pending disk reserve')
   x=None;f=None
   try:
    with lock:
     l.need(not failed.is_set(),'worker cancelled');f=log.open('xb');x=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,env={**os.environ,'OMP_NUM_THREADS':'1'});active[i]=x
    rc=x.wait(timeout=min(1800,max(1,7200-(time.monotonic()-t))));l.need(rc==0,'worker failed');f.close();z=dict(worker=i,cmd=cmd,pid=x.pid,exit=rc,files={q.name:l.sha(q)for q in(g,mv,log)});immutable(panel+'/'+receipt.name,l.canon(z)+b'\n');return z
   except BaseException:
    abort()
    if x is not None:x.wait()
    raise
   finally:
    if f is not None and not f.closed:f.close()
    with lock:active.pop(i,None)
  with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS)as ex:
   fs=[ex.submit(worker,i)for i in range(WORKERS)]
   try:wr=[f.result()for f in fs]
   except BaseException:
    abort()
    for f in fs:f.cancel()
    raise
  workers_all[panel]=wr;rr=[];seen_set=set()
  for i in range(WORKERS):
   groups=collections.defaultdict(list)
   for z in csv.DictReader((d/f'worker{i}.moves.tsv').open(),delimiter='\t'):groups[int(z['pair']),int(z['candidate_color'])].append(z)
   for g in csv.DictReader((d/f'worker{i}.games.tsv').open(),delimiter='\t'):
    pnum=int(g['pair']);color={'white':0,'black':1}[g['candidate_color']];l.need(0<=pnum<64 and pnum%WORKERS==i and (pnum,color)not in seen_set,'pair worker/order/duplicate');seen_set.add((pnum,color));q=validate_game(g,groups.pop((pnum,color),[]),panelstart[pnum],digest,known);rr.append(q)
   l.need(not groups,'orphan move records')
  l.need(seen_set=={(i,c)for i in range(64)for c in (0,1)},'incomplete paired campaign; no score');records[panel]=rr
 # Same pair intentionally can repeat paths under swapped colors; independent units are pairs. Cross-pair collisions flagged symmetrically.
 owners=collections.defaultdict(set);pathowners=collections.defaultdict(set)
 for panel,rr in records.items():
  for q in rr:
   pair=(panel,q['pair']);pathowners[q['path']].add(pair)
   for k in q['keys']:owners[k].add(pair)
 cross=set().union(*(v for v in owners.values()if len(v)>1));duplicate=set().union(*(v for v in pathowners.values()if len(v)>1));reports={}
 for panel,rr in records.items():
  bad={q['pair']for q in rr if q['known_hit']or q['overrun']or (panel,q['pair'])in cross|duplicate};raw=summarize(rr,list(range(64)));strict=summarize(rr,[i for i in range(64)if i not in bad]);reports[panel]=dict(raw=raw,strict=strict,strict_excluded_pairs=len(bad),known_path_hit_games=sum(q['known_hit']for q in rr),cross_pair_path_overlap_pairs=sum((panel,i)in cross for i in range(64)),duplicate_full_path_pairs=sum((panel,i)in duplicate for i in range(64)),overrun_games=sum(q['overrun']>0 for q in rr),actual_nodes=sum(sum(q['nodes'])for q in rr),actual_legal_plies=sum(q['plies']for q in rr),unique_full_paths=len({q['path']for q in rr}))
  immutable(panel+'/AGGREGATE-REPORT.json',l.canon(reports[panel])+b'\n')
 report=dict(run=RUN,status='ACTUAL_FIXED_NODE_PAIRED_REVIEW_PENDING',panels=reports,games=512,pairs=256,all_raw_and_strict_contrasts_positive=all(q['raw']['gate']and q['strict']['gate']for q in reports.values()),actual_nodes=sum(q['actual_nodes']for q in reports.values()),scope='fixed-node Elo-equivalent descriptive, no official or time-control claim; strict excludes whole contaminated pairs, no replacement; all four raw and strict lower CI >.5 and >=32 strict pairs required for strong positive evidence',production_approved=False,champion_approved=False,training_authorized=False,worker_receipts=workers_all);immutable('REPORT.json',l.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':
 def stop(signum,frame):raise KeyboardInterrupt('match stop')
 signal.signal(signal.SIGTERM,stop);main()
