#!/usr/bin/env python3
"""Independent terminal V3 special replay; exact rare-first quotas and normal-stream exclusion. No engine execution or generation."""
import argparse,collections as C,fractions,hashlib,json,math,os,runpy,struct,sys,tempfile
from pathlib import Path
import chess,numpy as np
RUN='AG05-FRESH-V3-SPECIAL-20261225T2050Z'; SEED=2600550000; ATTEMPTS=6000; BATCH=32
NORMAL_RUN='AG05-FRESH-V3-NORMAL-20261225T2050Z'; NORMAL_SEED=2600450000; NORMAL_ATTEMPTS=18000; NORMAL_RECEIPT='03fba88c65f6aeee8a4bdaca20ceef551659709268b41230bd729373fdacaa23'; SPECIAL_REVIEW='9142d2ac4bbb477c1917b97387ad80b759396a181d37967c8e3754441fa248c4'; REFREEZE_VERIFIER='c579c24298c96308fdb0efa719ef29cc763854b10f232180617d38fd6adb1935'
DRIVER='699c0d262aac11fe404f89a64e549553bc26a57dc66bbb52fed5c4e6c394c6f7'; BASE='550f71713dc8d22be004478dece06dceddb399277c684e52d7061e011e483280'; PROOF='8081faba1c9adfeb0ce5ba809b6a1ce657ca947e57bf87a6173399cda29d862a'; TECH='cb7652a9187bfce87b46ec751a77803b7ac36d7b285e8bef87f953fcfdc08679'; BINARY='d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920'; NET='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
GOAL={'train':4000,'validation':1000}; PHASES=('opening','middlegame','endgame'); COLORS=('white','black'); MIN={'legal_ep':.002,'repetition2':.02,'halfmove50':.03,'promo':.03,'forcing2':.50,'pawnonly':.01,'reciprocal_rook':.05,'passed_pawn':.20}
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode(); h=lambda b:hashlib.sha256(b).hexdigest(); jl=lambda a:b''.join(canon(x)+b'\n'for x in a)
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def readj(p):return list(map(json.loads,p.read_bytes().splitlines()))
def key(b):
 p=[(sq,(0 if pc.color else 6)+pc.piece_type-1) for sq,pc in b.piece_map().items()];ks=[]
 for flip in (0,7,56,63):
  pairs=sorted((sq^flip,(code+6)%12 if flip&56 else code) for sq,code in p); occupied=sum(1<<sq for sq,_ in pairs); buf=bytearray(16)
  for i,(_,code) in enumerate(pairs):buf[i//2]|=code<<(4*(i%2))
  ks.append(struct.pack('<Q',occupied)+buf+bytes([int(not b.turn)^bool(flip&56)]))
 return h(min(ks))
def split(i):return 'validation' if hashlib.sha256(f'{RUN}:SPLIT:{i}'.encode()).digest()[0]<52 else 'train'
def phase(b):return 'endgame'if len(b.piece_map())<=12 else 'middlegame'if len(b.piece_map())<=24 else 'opening'
def state(b,k):
 legal=list(b.legal_moves);pm=b.piece_map();passed=False
 for color in (True,False):
  for s in b.pieces(chess.PAWN,color):
   f,r=chess.square_file(s),chess.square_rank(s)
   enemies=b.pieces(chess.PAWN,not color)
   if all(abs(chess.square_file(e)-f)>1 or (chess.square_rank(e)<=r if color else chess.square_rank(e)>=r)for e in enemies):passed=True
 return dict(fen=b.fen(en_passant='fen'),canonical_sha256=k,phase=phase(b),stm='white'if b.turn else 'black',legal_ep=b.has_legal_en_passant(),repetition2=b.is_repetition(2),halfmove50=b.halfmove_clock>=50,promo=any(m.promotion for m in legal),forcing2=sum(bool(b.is_capture(m)or b.gives_check(m)or m.promotion)for m in legal)>=2,pawnonly=all(p.piece_type in (chess.KING,chess.PAWN)for p in pm.values()),reciprocal_rook=bool(b.pieces(chess.ROOK,True)and b.pieces(chess.ROOK,False)),passed_pawn=passed)
def legal_path(moves):
 b=chess.Board();keys=[]
 for ply,u in enumerate(moves,1):
  m=chess.Move.from_uci(u);need(m in b.legal_moves and not b.is_game_over(claim_draw=False),'illegal path/terminal');b.push(m)
  if ply>=10:keys.append(key(b))
 return b,keys
def belongs(arr,k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(arr,v);return i<len(arr)and arr[i]==v
def replay(g,j,known,whole):
 i=g['index'];moves=g['moves'];s=g['stats'];need(i==j['index'] and moves[:12]==j['moves_uci'] and g['samples']==[] and s['nodes_sampled']==s['searches_sampled']==0 and s['nodes_are_real'] is True,'raw game provenance');need(12<=len(moves)<=300 and 0<=s['nodes_fast']<=2500*s['searches_fast'] and 0<=s['nodes_scout']<=20000,'raw nodes/plies')
 b=chess.Board();hit=False;rs=[];gsha=h(canon(g));plyct=0
 for ply,u in enumerate(moves,1):
  m=chess.Move.from_uci(u);need(m in b.legal_moves and not b.is_game_over(claim_draw=False),'illegal actual game');b.push(m);plyct+=1
  if ply<10:continue
  k=key(b)
  if whole(k):hit=True
  if ply>=16 and ply<len(moves) and (ply-16)%3==0 and not b.is_check() and not b.is_game_over()and not b.is_repetition(3) and not known(k) and not whole(k):
   z=state(b,k);z.update(index=i,ply=ply,split=split(i),history_sha256=h(canon(moves[:ply])),game_sha256=gsha,id=h(canon([gsha,ply,k])));rs.append(z)
 if g['over']=='opening_rejected':need(not s['scout_accepted']and s['nodes_fast']==0,'rejection mismatch');return 'opening_rejected',[],plyct
 need(s['scout_accepted'] and s['nodes_scout']==20000 and abs(s['scout_cp'])<=100,'scout gate')
 result=b.result(claim_draw=False)
 if result=='*'and(b.is_repetition(3)or b.is_fifty_moves()):result='1/2-1/2'
 need((result=='*')==(g['over']=='ply-limit')and g['over']not in ('threefold-next','50claim'),'termination')
 # independently bind concrete terminal kind, not only result
 if result!='*':
  mapping={'checkmate':b.is_checkmate(),'stalemate':b.is_stalemate(),'insufficient':b.is_insufficient_material(),'threefold':b.is_repetition(3),'50':b.is_fifty_moves(),'75':b.is_seventyfive_moves(),'fivefold':b.is_fivefold_repetition()}
  need(mapping.get(g['over'],False),'concrete terminal kind '+g['over'])
 return ('censored',[],plyct)if result=='*'else ('test_overlap',[],plyct)if hit else ('complete',rs,plyct)
def cells(goals):return {(sp,ph,stm):goal//(4 if ph=='middlegame'else 8)for sp,goal in goals.items()for ph in PHASES for stm in COLORS}
def summarize_select(rows,goals=GOAL):
 groups=C.defaultdict(set);seen=set();games={};bycell=C.defaultdict(list)
 for r in rows:
  need(r['id']not in seen and r['split']==split(r['index']) and games.setdefault(r['index'],r['split'])==r['split'],'candidate identity');seen.add(r['id']);groups[r['canonical_sha256']].add(r['split'])
 owner={k:sorted(v)[int(h(canon([RUN,k]))[:8],16)%len(v)]for k,v in groups.items()}
 for r in rows:
  if owner[r['canonical_sha256']]==r['split']:bycell[(r['split'],r['phase'],r['stm'])].append(r)
 goalcells=cells(goals);byfeat={};short={}
 for c in goalcells:
  owned=bycell[c];byfeat['|'.join(c)]={}
  for feature in list(MIN)+['all']:
   a=[r for r in owned if feature=='all'or r[feature]];byfeat['|'.join(c)][feature]={'rows':len(a),'canonical':len({r['canonical_sha256']for r in a}),'games':len({r['index']for r in a})}
 for sp,n in goals.items():
  a=[r for c,rr in bycell.items()if c[0]==sp for r in rr]
  for feature,frac in MIN.items():
   miss=math.ceil(n*frac)-len({r['canonical_sha256']for r in a if r[feature]})
   if miss>0:short[sp+':'+feature]=miss
 supply=dict(scope='ACTUAL_ELIGIBLE_PRESELECTION_CANONICAL_GAME_SUPPLY_BEFORE_CAP_SPACING',necessary_canonical_shortfalls=short,canonical_groups=len(groups),cross_split_groups=sum(len(v)>1 for v in groups.values()),cells=byfeat,ownership='hash(RUN,canonical) among observed candidate splits before selection')
 selected=[];chosen=set();usedplies=C.defaultdict(list);counts=C.Counter();details={}
 for sp,n in goals.items():
  pool=sorted((r for c,rr in bycell.items()if c[0]==sp for r in rr),key=lambda r:h(canon([RUN,r['id']])))
  minimum={k:math.ceil(n*v)for k,v in MIN.items()}
  available={k:len({r['canonical_sha256']for r in pool if r[k]})for k in MIN}
  current=C.Counter()
  # Independent scanning implementation. Candidates rejected by capacity/spacing
  # cannot become eligible later, so scan from earliest currently eligible entry.
  exhausted=set()
  def eligible(r):
   c=(sp,r['phase'],r['stm']);k=r['canonical_sha256'];i=r['index'];p=r['ply']
   return counts[c]<goalcells[c] and k not in chosen and len(usedplies[i])<4 and all(abs(p-q)>=12 for q in usedplies[i])
  def take(r):
   selected.append(r);chosen.add(r['canonical_sha256']);usedplies[r['index']].append(r['ply']);counts[sp,r['phase'],r['stm']]+=1
   current.update(k for k in MIN if r[k])
  targeted=0
  # A separate cursor per feature avoids quadratic rescanning while keeping
  # the independently constructed pool ordering and exact scarcity tie-break.
  byfeature={k:tuple(r for r in pool if r[k])for k in MIN};cursor=C.Counter()
  while targeted<n//4:
   unmet=[k for k in MIN if k not in exhausted and current[k]<minimum[k]]
   if not unmet:break
   feature=sorted(unmet,key=lambda k:(fractions.Fraction(available[k],minimum[k]-current[k]),k))[0]
   choices=byfeature[feature]
   while cursor[feature]<len(choices):
    r=choices[cursor[feature]];cursor[feature]+=1
    if eligible(r):take(r);targeted+=1;break
   else:exhausted.add(feature)
  for r in pool:
   if eligible(r):take(r)
  actual=sum(v for c,v in counts.items()if c[0]==sp)
  details[sp]=dict(targeted=targeted,representative=actual-targeted,supply=available,short_cells={'|'.join(c):v-counts[c]for c,v in goalcells.items()if c[0]==sp and counts[c]!=v},quota_shortfalls={k:minimum[k]-current[k]for k in MIN if current[k]<minimum[k]})
 return selected,supply,{'|'.join(k):v for k,v in counts.items()},details

def terminal_files(out,attempts,include_supply=True):
 rawnames={f'RAW-{b:06d}.json'for b in range(0,attempts,BATCH)}
 meta={'CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json'}
 if include_supply:meta.add('PRESELECTION-SUPPLY.json')
 need(out.is_dir()and not out.is_symlink() and {p.name for p in out.iterdir()}==rawnames|meta and all(p.is_file()and not p.is_symlink()for p in out.iterdir()),'terminal complete exact files required')
 return {p.name:sha(p)for p in out.iterdir()}

def decode_raw_batch(a,b,chunk,expected_cmd):
 inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in chunk).encode()
 raw=a['stdout_utf8'].encode();err=a['stderr_utf8'].encode()
 need(a['batch']==b and a['cmd']==expected_cmd and a['exit']==0 and a['input_sha256']==h(inp)and a['raw_stdout_sha256']==h(raw)and a['stderr_sha256']==h(err)and a['source_binary_sha256']==BINARY and len(raw)<=2**20 and len(err)<=65536,'raw receipt')
 gg=list(map(json.loads,raw.splitlines()))
 need([z['index']for z in gg]==[z['index']for z in chunk],'raw ids')
 return gg

def normal_exclusion(root,expected_cmd):
 # Previously independently verified terminal normal stream is pinned bytewise.
 # Rehash ALL normal files, including preselection supply, and enumerate every
 # legal raw history from ply 10 (accepted, rejected, censored, overlaps alike).
 n=root/'day25-expansion/agent05-v3-normal'
 rp=root/'day25-expansion/agent05-v3/AG07-NORMAL-SOURCE-RECEIPT.json'
 need(rp.is_file()and not rp.is_symlink()and sha(rp)==NORMAL_RECEIPT,'normal independent receipt pin')
 r=json.loads(rp.read_text());before=terminal_files(n,NORMAL_ATTEMPTS)
 refs={k:v for k,v in before.items()if k!='PRESELECTION-SUPPLY.json'}
 need(r['independent_replay']is True and r['source_run']==NORMAL_RUN and r['status']=='SOURCE_GATE_REVIEW_PENDING' and r['training_authorized']is False and r['labels_authorized']is False and r['source_artifact_hashes']==refs and r['supply_sha256']==before['PRESELECTION-SUPPLY.json'],'normal reference artifact mismatch')
 hold=readj(n/'HOLDOUT.jsonl');need(len(hold)==384 and C.Counter(z['arm']for z in hold)=={'node':128,'time':256},'normal holdout count')
 nk=set()
 for z in hold:
  board,keys=legal_path(z['moves_uci']);need(len(z['moves_uci'])==12 and keys==z['suffix_keys'] and z['opening_key']==keys[-1] and z['fen']==board.fen(en_passant='fen'),'normal holdout path mismatch')
  nk.update(keys)
 jobs=readj(n/'JOBS.jsonl');need([z['index']for z in jobs]==list(range(NORMAL_SEED,NORMAL_SEED+NORMAL_ATTEMPTS)),'normal job ids')
 count=0;plies=0
 for b in range(0,NORMAL_ATTEMPTS,BATCH):
  chunk=jobs[b:b+BATCH]
  for g,j in zip(decode_raw_batch(json.loads((n/f'RAW-{b:06d}.json').read_text()),b,chunk,expected_cmd),chunk):
   need(g['moves'][:12]==j['moves_uci'],'normal raw opening')
   _,keys=legal_path(g['moves']);nk.update(keys);plies+=len(g['moves']);count+=1
 need(count==NORMAL_ATTEMPTS and plies==r['independent_legal_plies'] and terminal_files(n,NORMAL_ATTEMPTS)==before and sha(rp)==NORMAL_RECEIPT,'normal source changed or incomplete')
 return refs,nk,count,plies

def actual(root,terminal,receipt,lease):
 need(bool(lease),'exclusive terminal verification lease required');out=root/'day25-expansion/agent05-v3-special';source=root/'day25-expansion/agent05-v3';r2=root/'day25-expansion/agent05-source-driver'
 need(out.is_dir()and not out.is_symlink()and not receipt.exists(),'isolated terminal output/existing receipt');before=terminal_files(out,ATTEMPTS);t=json.load(open(terminal));need(t==dict(schema='AG07_V3_SPECIAL_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,source_report_sha256=before['SOURCE-REPORT.json'],producer_exit=0,no_active_source_process=True,exclusive_verify_lease=lease),'coordinator terminal receipt mismatch')
 # independently replay all 304 historical references without running producer code.
 base=r2/'rare_fresh_source_v2_r2_verifyfix.py';driver=source/'source_v3_parallel.py';tech=source/'TECHNICAL-PATH-EXCLUSION.json';rev=source/'AG07-SPECIAL-PARALLEL-REVIEW.json';rr=r2/'R2-INDEPENDENT-REFREEZE.json';rootproof=r2/'R2-REFREEZE-PROOF.json';review=r2/'R2-EXCLUSION-REVIEW.json';binary=root/'gen17-night/selfplay_equalgame_scout_realized_noteacher';net=root/'gen17-recovery/gen13-c0.bnn'
 need(all(sha(p)==s for p,s in [(base,BASE),(driver,DRIVER),(tech,TECH),(binary,BINARY),(net,NET),(rev,SPECIAL_REVIEW)]),'actual pin mismatch')
 need(json.load(open(rr))['exclusion_proof_sha256']==PROOF,'R2 receipt mismatch')
 with tempfile.TemporaryDirectory(prefix='ag07-v3-refreeze-')as tmp:
  old=sys.argv;tmpfile=Path(tmp)/'proof.json';script=Path(__file__).with_name('refreeze_independent.py');need(sha(script)==REFREEZE_VERIFIER,'independent refreeze implementation pin');sys.argv=[str(script),str(root),str(base),str(review),str(tmpfile)]
  try:g=runpy.run_path(str(script),run_name='__main__')
  finally:sys.argv=old
  p=json.load(open(tmpfile));rp=json.load(open(rootproof));need(p['proof']==rp['proof']and p['exclusion_proof_sha256']==rp['exclusion_proof_sha256']==PROOF,'actual independent R2 proof replay mismatch')
 prior,test,un,wu=g['prior'],g['test'],g['un'],g['wu'];techdata=json.load(open(tech));techkeys={k for z in techdata['paths']for k in z['path_keys']};need(len(techkeys)==559,'technical exclusion keys');test=set(test)|techkeys
 expected_cmd=[str(binary),'--eval-file',str(net),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
 normal_refs,normalkeys,normalcount,normalplies=normal_exclusion(root,expected_cmd)
 test.update(normalkeys)
 def oldwhole(k):return k in test or belongs(wu,k)
 def known(k):return k in prior or oldwhole(k)or belongs(un,k)
 c=json.load(open(out/'CONTRACT.json'));expected=dict(schema='AG05_V3_SOURCE_ONLY_V1',run=RUN,stream='special',seed=SEED,attempts=ATTEMPTS,train=4000,dev=1000,source_only=True,training_authorized=False,labels_authorized=False,historical_clearance=False,exclusions=p['proof'],normal_refs=normal_refs,normal_paths_sha256=h(canon(sorted(normalkeys))),self_sha256=DRIVER,review_sha256=sha(rev),independent_refreeze_receipt_sha256=sha(rr),holdout_sha256=before['HOLDOUT.jsonl'],jobs_sha256=before['JOBS.jsonl'],technical_exclusion_sha256=TECH,technical_exclusion_unique_keys=559,technical_reserved_seeds=[2600999000,2600999015],parallel_workers=4,parallel_batch_pending_cap=8*1024**2)
 need(c==expected,'immutable source contract mismatch');need(json.load(open(rev))==dict(schema='AG05_AG07_V3_STATIC_REVIEW_V1',stream='special',source_run=RUN,driver_sha256=DRIVER,base_sha256=BASE,r2_exclusion_proof_sha256=PROOF,substantive_independent_review_pass=True,normal_receipt_sha256=NORMAL_RECEIPT),'static review mismatch')
 hold=readj(out/'HOLDOUT.jsonl');need([(z['arm'],z['index'])for z in hold]==[(arm,j)for arm,n in [('node',128),('time',256)]for j in range(n)],'holdout arm/index count/order');hk=set()
 for z in hold:
  b,k=legal_path(z['moves_uci']);need(len(z['moves_uci'])==12 and k==z['suffix_keys']and len(set(k))==3 and z['opening_key']==k[-1]and z['fen']==b.fen(en_passant='fen')and not any(x in hk or known(x)for x in k),'holdout suffix collision');hk.update(k)
 def whole(k):return k in hk or oldwhole(k)
 jobs=readj(out/'JOBS.jsonl');need([z['index']for z in jobs]==list(range(SEED,SEED+ATTEMPTS)),'job ordering');jk=set()
 for j in jobs:
  b,k=legal_path(j['moves_uci']);need(len(j['moves_uci'])==12 and k==j['suffix_keys']and len(set(k))==3 and j['opening_key']==k[-1]and not any(x in jk or known(x)or whole(x)for x in k),'job path overlap');jk.update(k)
 pool=[];counts=C.Counter();nodes=plies=0;seen=set()
 for b in range(0,ATTEMPTS,BATCH):
  f=out/f'RAW-{b:06d}.json';a=json.load(open(f));chunk=jobs[b:b+BATCH];gg=decode_raw_batch(a,b,chunk,expected_cmd)
  for z,j in zip(gg,chunk):
   need(z['index'] not in seen,'duplicate raw job');seen.add(z['index']);status,rows,n=replay(z,j,known,whole);counts[status]+=1;pool.extend(rows);plies+=n;nodes+=z['stats']['nodes_fast']+z['stats']['nodes_scout'];need(nodes<=ATTEMPTS*(300*2500+20000),'node cap')
  if b%640==0:print('independent source replay',b+len(chunk),plies,nodes,flush=True)
 need(len(seen)==ATTEMPTS,'raw complete');rows,supply,actualcells,selection=summarize_select(pool);need(jl(rows)==(out/'FROZEN-SOURCE-ROWS.jsonl').read_bytes()and canon(supply)+b'\n'==(out/'PRESELECTION-SUPPLY.json').read_bytes(),'independent canonical supply/selection mismatch')
 amount=C.Counter(z['split']for z in rows);stats={sp:{k:sum(z[k]for z in rows if z['split']==sp)for k in MIN}for sp in GOAL};rare=[sp+':'+k for sp,n in GOAL.items()for k,v in MIN.items()if stats[sp][k]<math.ceil(n*v)];passed=amount==GOAL;need(not passed or actualcells=={'|'.join(k):v for k,v in cells(GOAL).items()},'phase/STM cell mismatch');need(all(z['targeted']<=GOAL[sp]//4 for sp,z in selection.items()),'target cap');result=dict(counts=dict(amount),stats=stats,quota_minima=MIN,failed_quotas=rare,source_count_pass=passed,status='SOURCE_GATE_REVIEW_PENDING'if passed and not rare else 'SOURCE_GATE_BLOCK',training_authorized=False,labels_authorized=False,run=RUN,cells=actualcells,selection=selection,supply_sha256=before['PRESELECTION-SUPPLY.json'],game_counts=dict(counts),actual_nodes=nodes,source_rows_sha256=before['FROZEN-SOURCE-ROWS.jsonl'],contract_sha256=before['CONTRACT.json']);need(json.load(open(out/'SOURCE-REPORT.json'))==result,'source report mismatch');need(terminal_files(out,ATTEMPTS)==before,'source modified during independent replay');n=root/'day25-expansion/agent05-v3-normal';nr=terminal_files(n,NORMAL_ATTEMPTS);need({k:v for k,v in nr.items()if k!='PRESELECTION-SUPPLY.json'}==normal_refs and nr['PRESELECTION-SUPPLY.json']==json.loads((source/'AG07-NORMAL-SOURCE-RECEIPT.json').read_text())['supply_sha256'] and sha(source/'AG07-NORMAL-SOURCE-RECEIPT.json')==NORMAL_RECEIPT,'normal exclusion changed during special replay')
 # Label wrapper excludes supply file from source_artifact_hashes by schema; include separately as immutable digest above.
 result.update(independent_replay=True,source_run=RUN,source_artifact_hashes={k:v for k,v in before.items()if k!='PRESELECTION-SUPPLY.json'},independent_legal_plies=plies,independent_jobs_suffix_keys=len(jk),independent_holdout_suffix_keys=len(hk),independent_normal_whole_path_keys=len(normalkeys),independent_normal_raw_games=normalcount,independent_normal_raw_plies=normalplies,independent_normal_receipt_sha256=NORMAL_RECEIPT,independent_refreeze_proof_sha256=PROOF,coordinator_terminal_receipt_sha256=sha(terminal),exclusive_verification_lease=lease,verifier_sha256=sha(Path(__file__)))
 with receipt.open('xb')as f:f.write(canon(result)+b'\n');f.flush();os.fsync(f.fileno())
 print('AG07 independently verified terminal V3 SPECIAL',result['status'],len(rows),plies,nodes,sha(receipt),flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--terminal-receipt',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--lease',required=True);a=p.parse_args();actual(a.root.resolve(strict=True),a.terminal_receipt,a.receipt,a.lease)
if __name__=='__main__':main()
