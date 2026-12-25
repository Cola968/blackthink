"""TRUE20K expansion on existing local original full legal histories. Quarantine only."""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,sys,csv,subprocess,concurrent.futures,time,os,tarfile
P=Path(__file__).resolve().parent;B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
def digeststr(x):return hashlib.sha256(x.encode()).hexdigest()
def seq(rs):h=hashlib.sha256();[h.update(js(x).encode())for x in rs];return h.hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
prior=json.load((P.parent/'state-replacement-small/SELECTION.json').open())
lists=prior['known_exclusion_lists']
for f,h in lists.items():assert sha(B/f)==h
union=np.unique(np.concatenate([np.fromfile(B/f,'<u8')for f in lists]));assert len(union)==13524635
prev_receipts=dict(prior['prior_technical_receipts'])
prev_receipts['day25-expansion/state-replacement-small/FROZEN.jsonl']='eba42b5248de73044436a2c98ca3732a5ba218826989e0b19e5a760c8af0767b'
prev_receipts['day25-expansion/state-aliasing/FROZEN.jsonl']='3965684cec82089594cddef895f8d162e4fb572a92ed8cf98d773097b1196074'
old=P.parent/'state-replacement-small/train_candidate-TRUE20K-QUARANTINE.jsonl'
assert sha(old)==json.load((P.parent/'state-replacement-small/SPLIT-MANIFEST.json').open())['splits']['train_candidate']['split_file_sha256']
base_count=sum(1 for _ in old.open());assert base_count==8192
global_phase=collections.Counter(tuple((r['phase'],r['stm'])) for r in map(json.loads,old.open()))
used_games=set();used_keys=set()
def exclude(path):
 for l in path.open():
  r=json.loads(l);used_games.add(r['game_id']);used_keys.add(r['network_symmetry_sha256'])
for f,h in prev_receipts.items():
 assert sha(B/f)==h;exclude(B/f)
m=json.load(M.open());a=json.load(A.open());jobs=[j for j in m['shards']if j['name']in a['shards']];assert len(jobs)==411
net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
base=B/'compute-coordinator-20261225/BT-C-001/base'
producer=dict(pinned_source_commit='39f631be163c849088ffe4aa9b77fdf59b7fd0fe',probe_sha256=sha(P/'probe'),probe_source_sha256=sha(P/'probe.cpp'),linked_libbt_sha256=sha(base/'build/libbt.a'),engine_source_sha256={f:sha(base/'src'/f)for f in ('search.cpp','search.hpp','position.cpp','position.hpp','evaluator.cpp','evaluator.hpp','nnue.cpp','nnue.hpp','movegen.cpp','tt.cpp','see.cpp','eval.cpp')},net_sha256=sha(net),nodes=20000,threads=1,hash_mb=2,profile='PawnHist1 ContHist1 CaptHist1 BadCaptOrder2 IIR1 TTEval2 Razor1 LmrAdapt1 LmrHist1 HistPrune1 FutLmr1; own_label, other defaults',actual_driver='fresh Search(2) each row, actual SearchResult.nodes, true full original history and rule-state only',build_flags='-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread')
phash=digeststr(js(producer));print('producer',phash,flush=True)
def source(j):
 name=j['name'];f=S/name/'retained.jsonl';g=S/name/'games-complete.jsonl';rep=S/name/'REPORT.json';z=a['shards'][name]
 assert sha(f)==j['retained_sha256']==z['rows_sha256'] and sha(rep)==z['report_sha256']
 rr=json.load(rep.open());gsha=sha(g);assert rr['files']['games-complete.jsonl']==gsha and rr['files']['retained.jsonl']==j['retained_sha256']
 return f,g,dict(report_sha256=z['report_sha256'],rows_sha256=j['retained_sha256'],complete_games_sha256=gsha)
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return i<len(union)and union[i]==v
def select(d,idx,goal):
 # deterministic scope: 32 consecutive source shards per batch, final batch remainder; hold unused source candidates for a later bounded sweep only if needed.
 offset=(idx%13)*32;group=jobs[offset:offset+32];assert group
 stkeys=[(p,c)for p in ('opening','endgame','middlegame')for c in ('white','black')]
 quota={k:goal//8*(2 if k[0]=='middlegame'else 1)for k in stkeys}
 for k in stkeys[:goal-sum(quota.values())]:quota[k]+=1
 pool={k:[]for k in stkeys};counts=collections.Counter();sources={};game_split={}
 for j in group:
  f,g,rec=source(j);name=j['name'];sources[name]=rec;per={}
  for n,line in enumerate(f.open()):
   r=json.loads(line);counts['scanned']+=1;gid=r['game_id'];key=r['network_symmetry_sha256'];sp=r['split']
   if gid in game_split:assert game_split[gid]==sp
   else:game_split[gid]=sp
   if sp!='train_candidate':counts['original_devval_excluded']+=1;continue
   if gid in used_games or key in used_keys:counts['prior_technical_or_produced']+=1;continue
   if excluded(key):counts['known_exclusion']+=1;continue
   st=r['phase'],r['stm']
   if st not in pool:counts['other_phase']+=1;continue
   pr=digeststr(f'202612251745:{idx}:{gid}:{key}:{st}')
   k=gid,st;entry=(pr,name,n,digeststr(line),r)
   if k not in per or pr<per[k][0]:per[k]=entry
  for (gid,st),entry in per.items():pool[st].append(entry)
  print('part',idx,'scanned',name,counts['scanned'],flush=True)
 cache={};local_g=set();local_k=set();chosen=[];skips=collections.Counter()
 # Full actual complete game legality (not just selected prefix) with exact prefix FEN/canonical/source-row binding.
 def add(entry):
  _,name,n,line_sha,r=entry;gid=r['game_id'];key=r['network_symmetry_sha256']
  if gid in local_g or key in local_k:return False
  if name not in cache:cache[name]={f'GEN17-SELF-NNUE-{x["seed"]}':x for x in map(json.loads,(S/name/'games-complete.jsonl').open())}
  og=cache[name].get(gid)
  if not og or og['result']=='*' or len(og['moves'])<r['ply'] or og['result']!=r['game_result_white']:skips['missing_completed_game']+=1;return False
  b=chess.Board();snap=None
  for j,u in enumerate(og['moves']):
   move=chess.Move.from_uci(u)
   if not b.is_legal(move):raise ValueError(f'illegal full game {gid} {j}')
   b.push(move)
   if j+1==r['ply']:snap=b.copy(stack=True)
  if snap is None:raise ValueError('missing selected ply')
  b=snap;true=b.fen(en_passant='fen');hist=og['moves'][:r['ply']]
  assert r['fen'] in (true,b.fen()) and digest(b)==key and b.is_valid()
  recon=chess.Board(None);recon.set_piece_map(b.piece_map());recon.turn=b.turn;recon.castling_rights=chess.BB_CORNERS;recon.castling_rights=recon.clean_castling_rights()
  if not recon.is_valid() or b.is_game_over(claim_draw=False)or b.is_repetition(3)or not any(recon.legal_moves):skips['terminal_or_invalid']+=1;return False
  local_g.add(gid);local_k.add(key)
  chosen.append(dict(id=len(chosen),original_split='train_candidate',phase=r['phase'],stm=r['stm'],game_id=gid,network_symmetry_sha256=key,source_shard=name,source_row_index=n,source_row_sha256=line_sha,source_row_fen=r['fen'],true_fen=true,reconstructed_fen=recon.fen(),history_moves=hist,full_game_sha256=digeststr(js(og)),full_game_plies=len(og['moves']),ply=r['ply'],source_shard_sha256=sources[name]['rows_sha256'],training_authorized=False))
  return True
 # Global phase/colour deficit selection, not first-group greedy exhaustion.
 queues={st:iter(sorted(pool[st],key=lambda x:x[0]))for st in stkeys};selected=collections.Counter();weights={st:(.25 if st[0]=='middlegame'else .125)for st in stkeys};result={}
 while queues and len(chosen)<goal:
  st=max(queues,key=lambda k:weights[k]*(sum(global_phase.values())+len(chosen)+1)-global_phase[k]-selected[k])
  try:e=next(queues[st])
  except StopIteration:del queues[st];continue
  if add(e):selected[st]+=1
 for st in stkeys:result['/'.join(st)]={'nominal_quota':quota[st],'selected':selected[st],'pool':len(pool[st])}
 assert len(chosen)==len(local_g)==len(local_k) and not local_g&used_games and not local_k&used_keys
 assert all(not excluded(r['network_symmetry_sha256'])for r in chosen)
 atomic(d/'FROZEN.jsonl',''.join(js(r)for r in chosen))
 sel=dict(selection_code_sha256=sha(Path(__file__)),scope='quarantine, complete game legality + original row index/sha and original split, no training or transfer',part=idx,goal=goal,selected_rows=len(chosen),counts=dict(counts),quotas=result,actual_phase_color=dict(collections.Counter(r['phase']+'/'+r['stm']for r in chosen)),source_hashes=sources,excluded_prior_receipts=prev_receipts,known_exclusion_lists=lists,known_union_count=len(union),missing_exclusions=prior['missing_exclusions'],skips=dict(skips),frozen_sha256=sha(d/'FROZEN.jsonl'),producer_sha256=phash,training_authorized=False)
 atomic(d/'SELECTION.json',js(sel));print('FROZEN',idx,len(chosen),sel['actual_phase_color'],flush=True)
def run_part(d,idx,goal):
 start=time.monotonic();d.mkdir(exist_ok=True)
 if not (d/'SELECTION.json').exists():select(d,idx,goal)
 sel=json.load((d/'SELECTION.json').open());assert sel['frozen_sha256']==sha(d/'FROZEN.jsonl')and sel['producer_sha256']==phash
 rows=list(map(json.loads,(d/'FROZEN.jsonl').open()));assert len(rows)==sel['selected_rows']
 # Reconfirm previous exclusion and prior part total even during resume.
 assert len({r['game_id']for r in rows})==len(rows)==len({r['network_symmetry_sha256']for r in rows})
 assert all(r['game_id']not in used_games and r['network_symmetry_sha256']not in used_keys and not excluded(r['network_symmetry_sha256'])for r in rows)
 def worker(i):
  w=d/f'worker{i}';w.mkdir(exist_ok=True);data=rows[i::6];panel=''.join(f"{r['id']}\t{r['true_fen']}\t{r['reconstructed_fen']}\t{' '.join(r['history_moves'])}\n"for r in data);ip=digeststr(panel);binding=seq(data)
  if (w/'RECEIPT.json').exists():
   rec=json.load((w/'RECEIPT.json').open());assert rec['producer_sha256']==phash and rec['panel_sha256']==ip==sha(w/'PANEL.tsv')and rec['input_binding_sha256']==binding and rec['raw_sha256']==sha(w/'RAW.tsv')and rec['exit']==0 and rec['worker']==i and rec['rows']==len(data)
  else:
   # Failed/partial output is not reusable; retain it separately before new execution.
   for f in ('RAW.tsv','PROBE.log','PANEL.tsv'):
    if (w/f).exists():os.replace(w/f,w/(f+'.partial-'+str(time.time_ns())))
   atomic(w/'PANEL.tsv',panel);t=time.monotonic()
   with (w/'PROBE.log').open('wb')as log:r=subprocess.run([str(P/'probe'),str(net)],cwd=w,stdout=log,stderr=subprocess.STDOUT)
   assert r.returncode==0,(i,r.returncode)
   rec=dict(worker=i,rows=len(data),producer_sha256=phash,panel_sha256=ip,input_binding_sha256=binding,raw_sha256=sha(w/'RAW.tsv'),log_sha256=sha(w/'PROBE.log'),exit=r.returncode,wall_s=time.monotonic()-t)
  raw=list(csv.DictReader((w/'RAW.tsv').open(),delimiter='\t'));assert len(raw)==len(data)
  result=[];actual=0;rejected=collections.Counter()
  for q,z in zip(data,raw):
   assert z['arm']=='0' and int(z['id'])==q['id'] and z['fresh_tt_mb']=='2'
   b=chess.Board(q['true_fen']);legal={x.uci()for x in b.legal_moves}
   assert set(z['legal_moves'].split(','))==legal and z['bestmove']in legal and int(z['depth'])>0 and 0<int(z['nodes'])<=20000
   actual+=int(z['nodes'])
   if int(z['nodes'])!=20000:rejected['nonexact']+=1;continue
   if abs(int(z['score']))>=31872:rejected['mate']+=1;continue
   result.append(dict(q,teacher_cp_stm_true=int(z['score']),teacher_bestmove_true=z['bestmove'],actual_nodes_true=int(z['nodes']),teacher_depth_true=int(z['depth']),producer_sha256=phash,wdl_unknown=True,diagnostic_quarantine=True))
  calc=dict(actual_nodes=actual,accepted=len(result),rejected=dict(rejected),output_binding_sha256=seq(result))
  if (w/'RECEIPT.json').exists():assert all(rec[k]==v for k,v in calc.items())
  else:rec.update(calc);atomic(w/'RECEIPT.json',js(rec))
  print('worker complete',idx,i,rec['accepted'],rec['wall_s'],flush=True);return rec,result
 with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:parts=list(x.map(worker,range(6)))
 accepted=sorted([q for rec,rs in parts for q in rs],key=lambda r:r['id']);assert len({r['game_id']for r in accepted})==len(accepted)==len({r['network_symmetry_sha256']for r in accepted})
 atomic(d/'TRUE20K-QUARANTINE.jsonl',''.join(js(r)for r in accepted))
 report=dict(part=idx,selected=len(rows),accepted=len(accepted),actual_nodes=sum(r['actual_nodes']for r,rs in parts),actual_wall_s=time.monotonic()-start,producer=producer,producer_sha256=phash,worker_receipts=[r for r,rs in parts],frozen_sha256=sha(d/'FROZEN.jsonl'),selection_sha256=sha(d/'SELECTION.json'),output_sha256=sha(d/'TRUE20K-QUARANTINE.jsonl'),actual_phase_color=dict(collections.Counter(r['phase']+'/'+r['stm']for r in accepted)),prior_game_overlap=0,prior_canonical_overlap=0,known_exclusion_hits=0,missing_exclusions=prior['missing_exclusions'],training_authorized=False,release_approved=False)
 atomic(d/'REPORT.json',js(report))
 # Local verified archive only. No raw-data transfer.
 archive=d/'LOCAL-BACKUP.tar.gz';tmp=d/'LOCAL-BACKUP.tmp.tar.gz'
 with tarfile.open(tmp,'w:gz',compresslevel=3)as t:
  for f in ['FROZEN.jsonl','SELECTION.json','TRUE20K-QUARANTINE.jsonl','REPORT.json']+[f'worker{i}/{f}'for i in range(6)for f in ('PANEL.tsv','RAW.tsv','PROBE.log','RECEIPT.json')]:t.add(d/f,arcname=f)
 os.replace(tmp,archive)
 with tarfile.open(archive)as t:
  members=t.getmembers();assert len(members)==28
  for member in members:assert hashlib.file_digest(t.extractfile(member),'sha256').hexdigest()==sha(d/member.name)
 atomic(d/'COMPLETE.json',js(dict(report_sha256=sha(d/'REPORT.json'),archive_sha256=sha(archive),accepted=len(accepted),producer_sha256=phash)))
 return report
total=base_count
for idx in range(int(sys.argv[1]),int(sys.argv[2])):
 d=P/f'part-{idx:03d}'
 # Already completed prior parts verified, including actual backup receipt and output bytes. Never count unverified partial data.
 for before in range(int(sys.argv[1])) if idx==int(sys.argv[1]) else []:
  q=P/f'part-{before:03d}'
  assert (q/'COMPLETE.json').exists();c=json.load((q/'COMPLETE.json').open());r=json.load((q/'REPORT.json').open());assert c['report_sha256']==sha(q/'REPORT.json')and c['archive_sha256']==sha(q/'LOCAL-BACKUP.tar.gz')and r['output_sha256']==sha(q/'TRUE20K-QUARANTINE.jsonl')and c['accepted']==r['accepted']and c['producer_sha256']==phash
  assert not any(x['game_id']in used_games or x['network_symmetry_sha256']in used_keys for x in map(json.loads,(q/'FROZEN.jsonl').open()))
  exclude(q/'FROZEN.jsonl');total+=r['accepted'];global_phase.update(tuple(k.split('/')) for k,n in r['actual_phase_color'].items() for _ in range(n))
 if total>=100000:break
 goal=min(8192,100000-total)
 r=run_part(d,idx,goal)
 exclude(d/'FROZEN.jsonl');total+=r['accepted'];global_phase.update(tuple(k.split('/')) for k,n in r['actual_phase_color'].items() for _ in range(n))
 print('PART COMPLETE',idx,'net',r['accepted'],'cumulative',total,'actual_nodes',r['actual_nodes'],'wall',r['actual_wall_s'],flush=True)
 atomic(P/'PROGRESS.json',js(dict(existing_E036_train=base_count,net_total=total,last_complete_part=idx,target=100000,training_authorized=False,missing_exclusions=prior['missing_exclusions'])))
