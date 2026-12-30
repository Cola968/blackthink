import collections,hashlib,json,pathlib,os,time
import chess
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();D=N/'g4-h40-depth-stability-20261230';F=D/'freeze';R=D/'run';H=N/'handover-g3';O=N/'g4-h40-warm-replay-20261230';P=O/'freeze'
MF='762ef80ba06ec51e485c6e6f4cab7942b267a8c09c16ad525cae4a6f63c18879';AR='7fdd797117f46e3c7aaa571c5604759ccc943a51e386c1c462cdb67d7019209b'
SEED='RAM72-H40-WARM-REPLAY-v1'
def ck(x,m):
 if not x:raise RuntimeError(m)
def jd(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def main():
 t=time.monotonic();ck(os.sched_getaffinity(0)=={4}and not P.exists(),'affinity/fresh')
 ck(sha(F/'manifest.json')==MF and sha(D/'audit/receipt.json')==AR and jd(D/'audit/receipt.json')['status']=='COMPLETE_CLEAN_EVAL_ONLY','prior frozen audit')
 ar=jd(D/'audit/receipt.json');res=collections.defaultdict(dict)
 for cpu in (4,5):
  p=R/f'worker-{cpu}.jsonl';ck(sha(p)==ar['raw_files'][p.name],'prior ledger hash')
  for l in p.open():
   q=json.loads(l)
   if q['event']=='query':res[q['index']][q['budget']]=q
 rows=jd(F/'manifest.json');groups=collections.defaultdict(list)
 for i,r in enumerate(rows):groups[(r['role'],r['budget'])].append((i,r))
 for g,rs in groups.items():rs.sort(key=lambda x:(hx((SEED+'|'+x[1]['id']).encode()),x[1]['id']))
 cache={};selected=[];reasons=collections.Counter()
 for grp in sorted(groups):
  for i,r in groups[grp]:
   if sum(z['role']==grp[0]and z['budget']==grp[1]for z in selected)>=4:break
   w=r['source_wave'];wi=(r['gid']-(3500000000+w*100000))//10000;p=H/'runs'/f'wave-{w:03d}'/f'worker-{wi}'
   if (w,wi)not in cache:
    ck(sha(p/'receipt.json')==r['worker_receipt_sha']and sha(p/'all-trajectories.jsonl')==r['worker_ledger_sha'],'original raw worker pins')
    cache[w,wi]={g['game_id']:(g,hx(l))for l in(p/'all-trajectories.jsonl').open('rb')for g in[json.loads(l)]}
   g,h=cache[w,wi][r['gid']];ck(h==r['raw_line_sha']and g['scope']=='QUARANTINE_ONLY'and g['eligibility']=='NATURAL_ELIGIBLE'and g['initial_fen']==chess.STARTING_FEN and g['budget']==r['budget'],'original game receipt')
   qidx=r['ply']-len(g['prefix'])
   if qidx<0 or qidx+1>80:reasons['searched_plies_over80']+=1;continue
   hist=g['prefix']+[q['uci']for q in g['search']];ck(hist==r['full_history']and hist[:r['ply']]==r['history']and g['search'][qidx]['sel']and g['search'][qidx]['cp']==r['old_cp'],'historical sequence')
   b=chess.Board()
   for u in hist[:r['ply']]:b.push(b.parse_uci(u))
   ck(b.fen()==r['fen']and orbit(b).hex()==r['key'],'historical root')
   ck(res[i][r['budget']]['gid']==r['gid']and res[i][200000]['gid']==r['gid'],'prior reference binding')
   selected.append(dict(r,prior_index=i,original_prefix=g['prefix'],original_seed=g['seed'],selected_search_index=qidx,original_queries=g['search'][:qidx+1],cold16_prior=res[i][r['budget']],reference200k=res[i][200000]))
 ck(len(selected)==16 and len({r['gid']for r in selected})==16 and collections.Counter((r['role'],r['budget'])for r in selected)=={k:4 for k in groups},'balanced selection')
 nominal=sum((len(r['original_queries'])+2)*r['budget']for r in selected);upper=nominal+sum(len(r['original_queries'])+2 for r in selected)
 ck(upper<=35000000,'bounded replay')
 P.mkdir();(P/'manifest.json').write_text(json.dumps(selected,sort_keys=True,indent=2)+'\n');result=dict(status='FROZEN_EVAL_ONLY_NO_QUERY_YET',seed=SEED,prior_manifest_sha=MF,prior_audit_sha=AR,prior_gid_hold_sha=sha(F/'eval-only-source-gids.txt'),count=16,strata={f'{a}|{b}':4 for a,b in groups},excluded=dict(reasons),historical_queries=sum(len(r['original_queries'])for r in selected),cold_queries=32,nominal_native_nodes=nominal,conditional_upper_nodes=upper,manifest_sha=sha(P/'manifest.json'),source_sha=sha(pathlib.Path(__file__)),wall_seconds=time.monotonic()-t)
 (P/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()

