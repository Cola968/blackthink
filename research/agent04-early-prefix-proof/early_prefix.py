#!/usr/bin/env python3
"""Independent early 2,000 raw game + sampled/teacher identity proof, NOT corpus clearance.
Production requires root reviewed exact lease. No subprocess, network, extraction or label search.
"""
import argparse,collections,csv,datetime as dt,hashlib,io,json,os,pathlib,random,re,resource,stat,struct,time
import chess
P=pathlib.Path
BASE='bt-feature-audit/dot-40k-candidate-01'
LEDGER='day25-expansion/agent05-quarantine-outer-inventory'
SCOPE='AG04_EARLY_2000_PREFIX_LINKAGE_V1'; RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PIN={
 'OUTER-B1-B5-INTEGRATED-LEDGER.json':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09',
 'E110-B5-ACTUAL.json':'1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10',
 'E110-B5-AG07-ACTUAL.json':'339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2',
 'E111-B6-ACTUAL.json':'8c2174047c884e5a256d2e5524ea6c53634a0e5048389731feda18589231637a',
 'E111-B6-AG07-ACTUAL.json':'d8493695c7089282edd386aa1ed86bad614e07d41415796eebb16799c9ab54ab',
 'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json':'5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f',
 'E110-TELEMETRY-AG07-RETRY-ACTUAL.json':'c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915',
 'E110-EARLY-MANIFEST-AG07-ACTUAL.json':'733e0aae16f71477aee962be839b5d917ab96066047060a26a2a5a21851cb46f'}
SRC={BASE+'/prepare.py':'5d702a8b91d3c7d767f229a1d1762e1d0379c7bf0cbc78b9426108eebcdb4457',BASE+'/label.py':'c61944facafa945e60427634e636ae83bc609e3d556e6efb6b5d60b43c87954b',BASE+'/final-audit.py':'96c5c7aa83c0c991686746a5922efb6fc0db56e279543df0ff6dc10dc88fe215',BASE+'/games/config.json':'188713dddee78e7f0565319486b9f2465f30ad84f413bf60626986145de025ec',BASE+'/games/native.json':'093ca5c3104185309c036518f9371f61c842df27f8f3983a112b7023a98f232a',BASE+'/SHA256SUMS':'ba2bd124cb91246039a7cdd707518722749a6961f0c59e377f91d02dce86b821','kaggle-pilot-source/tools/nnue_data.py':'245c0d4c46c121b5607221a51c3ac36a0e4eb51f3c2b605da04016afce022df1','kaggle-pilot-source/tools/nnue_datagen_native.py':'c5f2eb5ee52481ce730987855316f14b2352271737d1e9271380f9b0ea300ad5','bt-feature-audit/asp-kaggle-source/opening_keys.py':'367b0951f4a51b54b1028bb0c28da6ae2a82f35ad8b22ecf34a74984c6f829b2','bt-feature-audit/dot-hardware-bench/direct.cpp':'f64b50802d5c4c3845821dd3bf9a71676d810484dbc821ca06fc6c9c4e7f8bff'}
CHESS={'__init__.py':'1fde6a8e932508d14b31f6a584497b49c2969fc3c7cdc675347f819f0d667a5b','engine.py':'40a1407749ea43b4ed3174f0603e0316a9c971b8943113fbea5be47c82bde22b','gaviota.py':'2ba4d8ebceb5538e52ace325dfbd71358596c52b4799911c77fe666b79df164d','pgn.py':'0e280ee44cb3c27cde903c40fe166419df71a030b05793c63f3e0ffffd6ff0c4','polyglot.py':'8dc20733bdc1297a9e8993a76737ba4f328a99185ae94b311ddbb5342fce32fc','svg.py':'32840c66e33bf55ea2de49eadc856d45dc3cd661b87a0a1ea99d8b6c3b143b99','syzygy.py':'e10e74b0b8174e85428945a975dfc2d67f521c6c5d941e998bdfca26f9ebf754','variant.py':'fc0b384707fc9ffb9348c4683fc430ee4ed5b601d9cc40cf7fc5ecda2d9cc431'}
N=2000; FALLBACK=1938; MAX_RECEIPT=2*2**20; MAX_META=16*2**20; HEX=re.compile('[0-9a-f]{64}'); UCI=re.compile('[a-h][1-8][a-h][1-8][nbrq]?')
sha=lambda b:hashlib.sha256(b).hexdigest()
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
now=lambda:dt.datetime.now(dt.timezone.utc)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def strict(x):return type(x)is int
def issha(x):return type(x)is str and HEX.fullmatch(x) is not None
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate key');d[k]=v
 return d
def bad(x):raise ValueError('invalid JSON '+x)
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def lines(b):
 need(b.endswith(b'\n'),'unterminated JSONL');return [parse(x)for x in b.splitlines()]
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
class Files:
 def __init__(self,root,guard):self.root=root;self.guard=guard;self.seen={}
 def path(self,name):
  p=P(name);need(type(name)is str and p.as_posix()==name and not p.is_absolute()and '..'not in p.parts,'relative path');f=self.root
  for n in p.parts:f=f/n;need(not f.is_symlink(),'symlink '+name)
  need(f.is_file(),'regular path '+name);return f
 def read(self,name,digest,size=None,cap=MAX_META):
  self.guard();need(issha(digest),'invalid SHA pin');p=self.path(name);s=stamp(p.stat());need(stat.S_ISREG(s[2])and s[3]<=cap and (size is None or s[3]==size),'bounded input '+name)
  fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as f:
   need(stamp(os.fstat(f.fileno()))==s,'input race');b=f.read(cap+1);need(stamp(os.fstat(f.fileno()))==s,'fd changed')
  need(stamp(p.stat())==s and len(b)==s[3] and sha(b)==digest,'input SHA/stat mismatch '+name)
  need(name not in self.seen or self.seen[name]==s,'input drift');self.seen[name]=s;return b
 def close(self):
  self.guard();need(all(stamp(self.path(n).stat())==s for n,s in self.seen.items()),'final input stat drift')
def refs(xs):
 d={}
 for x in xs:
  n=x['path'];need(n not in d and issha(x['sha256']) and strict(x['bytes']) and x['bytes']>=0,'file ref');d[n]={k:x[k]for k in ('path','sha256','bytes')}
 return d
def pinned_inputs(f):
 docs={k:parse(f.read(LEDGER+'/'+k,h))for k,h in PIN.items()}
 i=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];need(i['all_scoped_b1_b5_byte_digests_independently_verified']is True and i['actual_independent_byte_verified_count']==11514 and i['files_sha256']==sha(canon(i['files'])),'integrated independent receipt')
 allrefs=refs(i['files']);batches={}
 for tag,n in [('E110-B5',2384),('E111-B6',11)]:
  p=docs[tag+'-ACTUAL.json'];q=docs[tag+'-AG07-ACTUAL.json'];need(q['producer_receipt_sha256']==PIN[tag+'-ACTUAL.json'] and q['independent_exact_file_digest_equality']is True and p['files_sha256']==q['files_sha256']==sha(canon(p['files'])) and p['file_count']==q['file_count']==n,'independent batch receipt');batches[tag]=refs(p['files'])
 raw={k:v for k,v in batches['E110-B5'].items()if k.startswith(BASE+'/games/games/')};need(len(raw)==N and sum(x['bytes']for x in raw.values())==16899613 and raw=={k:v for k,v in allrefs.items()if k.startswith(BASE+'/games/games/')},'exact early raw scope')
 need(set(raw)=={BASE+f'/games/games/{i:09d}.json'for i in range(N)},'exact game paths');d=f.root/BASE/'games/games';need({str(x.relative_to(f.root))for x in d.iterdir()}==set(raw),'actual raw path set')
 b6=batches['E111-B6'];need(set(b6)=={BASE+'/'+n for n in ['FINAL-AUDIT.json','REPORT.json','candidates.jsonl','selection.json','uniform40k-candidate.jsonl',*[f'labels-{i}.tsv'for i in range(6)]]},'exact B6 file scope')
 retained={**raw,**b6,**{BASE+'/'+n:allrefs[BASE+'/'+n]for n in ('teacher-fens.txt','games-manifest.jsonl')}}
 source={n:f.read(n,h)for n,h in SRC.items()}; cfg=parse(source[BASE+'/games/config.json']);need(cfg['seed']==2026122507 and cfg['random_plies']==10 and cfg['sample_every']==3 and cfg['max_plies']==300 and cfg['nodes']==4000 and cfg['fast_nodes']==1000 and cfg['generator_sha256']==SRC['kaggle-pilot-source/tools/nnue_data.py'],'config provenance')
 # Bind independent actual stats/manifest metadata receipts; do not re-read telemetry raw bodies.
 ti=docs['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'];mi=docs['E110-EARLY-MANIFEST-AG07-ACTUAL.json'];need(ti['draft_sha256']==PIN['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'] and ti['all_stats_byte_sha_equal']is True and ti['all_raw_game_digest_links_exact']is True and ti['stats_files']==2384 and ti['python_fallback_telemetry']==1 and mi['telemetry_independent_receipt_sha256']==PIN['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'] and mi['all_manifest_game_stats_digest_index_equal']is True and mi['manifest_rows']==1999 and mi['absent_fallback_raw_index']==FALLBACK and mi['absent_fallback_raw_retained']is True and mi['manifest_sha256']==retained[BASE+'/games-manifest.jsonl']['sha256'],'exact independent early metadata receipts')
 telemetry=docs['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'];need(ti['stats_files_sha256']==telemetry['files_sha256'] and telemetry['files_sha256']==sha(canon(telemetry['files'])) and telemetry['fallback_raw_game_paths']==[BASE+f'/games/games/{FALLBACK:09d}.json'],'fallback metadata binding');stats={x['game_index']:x for x in telemetry['files'] if x['path'].startswith(BASE+'/games/stats/')};need(set(stats)==set(range(N)),'stats linkage metadata coverage')
 for j,x in stats.items():
  rr=raw[BASE+f'/games/games/{j:09d}.json'];need((x['game_raw_path'],x['game_raw_sha256'],x['game_raw_bytes'])==(rr['path'],rr['sha256'],rr['bytes']) and x['path']==BASE+f'/games/stats/{j:09d}.json' and issha(x['sha256']),'stats metadata linkage')
 need(all(x['schema_type']==('python_fallback_telemetry'if j==FALLBACK else 'native_telemetry')for j,x in stats.items()),'fallback metadata type')
 return retained,cfg,stats
def key(board):
 nib=bytearray(16)
 for i,(_,p)in enumerate(sorted(board.piece_map().items())):nib[i//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(i%2))
 return struct.pack('<Q',int(board.occupied))+bytes(nib)+bytes([0 if board.turn else 1])
def canonical(board):return min(key(board),key(board.transform(chess.flip_horizontal)),key(board.mirror()),key(board.mirror().transform(chess.flip_horizontal)))
def position(board):return sha(' '.join(board.fen().split()[:5]).encode())
def split(i,seed):return 'validation'if int(sha(f'{seed}:split:{i}'.encode())[:16],16)%100<10 else 'train'
def phase(board):n=len(board.piece_map());return 'endgame'if n<=12 else 'middlegame'if n<=24 else 'opening'
def result_stm(result,turn):
 if result=='*':return None
 w={'1-0':1.0,'0-1':0.0,'1/2-1/2':0.5}[result];return w if turn else 1.0-w
def identical(a,b):return canon(a)==canon(b)
def legal_move(b,u):
 need(type(u)is str and UCI.fullmatch(u),'bad UCI');m=b.parse_uci(u);need(m in b.legal_moves,'illegal move');return m
SAMPLE={'ply','fen','position_id','score_cp','mate','bestmove'}
EXTRA={'game_index','split','result_stm','phase','network_symmetry_sha256'}
def verify_game(g,cfg,i,chosen,guard):
 need(set(g)=={'schema','index','engine_name','config_sha256','moves','samples','result','termination'} and strict(g['schema']) and g['schema']==1 and strict(g['index']) and g['index']==i and type(g['engine_name'])is str and g['engine_name'].lower().startswith('blackthink')and g['config_sha256']==sha(canon(cfg)),'raw game provenance')
 moves,samples=g['moves'],g['samples'];need(type(moves)is list and type(samples)is list and len(moves)<=cfg['max_plies'],'game limit');expected=list(range(cfg['random_plies'],len(moves),cfg['sample_every']));need([s['ply']for s in samples]==expected and all(strict(s['ply'])and set(s)==SAMPLE for s in samples),'raw sample order/schema')
 by={s['ply']:s for s in samples};need(set(chosen)<=set(by) and len(chosen)<=8,'selected sample subset');b=chess.Board();rng=random.Random(int(sha(f'{cfg["seed"]}:game:{i}'.encode())[:16],16));hd=hashlib.sha256();path_count=0
 for ply,u in enumerate(moves):
  guard();need(not b.is_game_over(claim_draw=True),'move after terminal');m=legal_move(b,u)
  if ply<cfg['random_plies']:need(m==rng.choice(sorted(b.legal_moves,key=lambda m:m.uci())),'seeded random prefix mismatch')
  if ply in by:
   s=by[ply];need((s['fen'],s['position_id'],s['bestmove'])==(b.fen(),position(b),u),'sample exact FEN/state/id/move mismatch');cp,mt=s['score_cp'],s['mate'];need((cp is None and mt is None)or (cp is None and strict(mt))or (mt is None and strict(cp)),'sample score type')
   if ply in chosen:
    x=chosen[ply];want={**s,'game_index':i,'split':split(i,cfg['seed']),'result_stm':result_stm(g['result'],b.turn),'phase':phase(b),'network_symmetry_sha256':sha(canonical(b))};need(identical(x,want),'selected exact source row mismatch');need(b.fullmove_number>=10 and not b.is_check() and not b.is_capture(m)and not m.promotion and mt is None and strict(cp)and abs(cp)<=1000,'selected intrinsic filter')
  b.push(m)
  if ply+1>=10:hd.update(canonical(b));path_count+=1
 out=b.outcome(claim_draw=True);need((out is not None or len(moves)==cfg['max_plies'])and (g['result'],g['termination'])==((out.result(),out.termination.name)if out else ('*','PLY_LIMIT')),'raw result/termination mismatch')
 return dict(plies=len(moves),samples=len(samples),selected_samples=len(chosen),post_ply9_paths=path_count,ordered_25B_paths_sha256=hd.hexdigest(),result=g['result'],termination=g['termination'])
def label_rows(batches,n):
 rows={}
 for j,b in enumerate(batches):
  need(b.endswith(b'\n'),'label TSV termination');reader=csv.DictReader(io.StringIO(b.decode()),delimiter='\t');need(reader.fieldnames==['position','actual_nodes','depth','bestmove','score','search_ns'],'label TSV schema')
  for x in reader:
   need(set(x)==set(reader.fieldnames)and all(type(v)is str for v in x.values()),'label row shape');row={k:int(x[k])for k in ('position','actual_nodes','depth','score','search_ns')};i=row['position'];need(0<=i<n and i%6==j and i not in rows and row['search_ns']>=0,'label exact ordinal/shard');row['bestmove']=x['bestmove'];rows[i]=row
 need(set(rows)==set(range(n)),'label ordinal coverage');return rows
def linked_labels(chosen,labels,retained,guard):
 accepted=[];ex=collections.Counter();nodes=0
 for i,x in enumerate(chosen):
  guard();a=labels[i];b=chess.Board(x['fen']);m=legal_move(b,a['bestmove']);n,d,score=a['actual_nodes'],a['depth'],a['score'];nodes+=n
  reason='invalid_node_budget'if not 0<n<=40000 else 'no_completed_depth'if d<1 else 'teacher_mate'if abs(score)>=31872 else 'teacher_large_score'if abs(score)>1000 else 'teacher_tactical_bestmove'if b.is_capture(m)or m.promotion else None
  if reason:ex[reason]+=1;continue
  accepted.append({**x,'source_score_cp':x['score_cp'],'source_bestmove':x['bestmove'],'score_cp':score,'bestmove':m.uci(),'teacher_actual_nodes':n,'teacher_depth':d,'teacher_requested_nodes':40000})
 need(identical(accepted,retained),'ordered retained label/source join mismatch');return ex,nodes

def finish_receipt(f,leasepath,raw,out,b,root,guard):
 need(len(b)<=MAX_RECEIPT,'receipt cap');guard()
 with out.open('xb')as o:o.write(b);o.flush();os.fsync(o.fileno())
 guard();need(out.read_bytes()==b,'receipt readback');fs=os.statvfs(root);need(fs.f_bavail*fs.f_frsize>=3017867264,'final persistent floor')
 # Exit0 requires current lease and unchanged exact input identities AFTER receipt fsync/readback.
 f.close();need(leasepath.read_bytes()==raw,'late lease drift');guard();return sha(b)

def run(root,leasepath,lease_sha,out):
 need(leasepath.is_file()and not leasepath.is_symlink()and leasepath.stat().st_size<=65536,'lease file');raw=leasepath.read_bytes();lease=parse(raw);need(raw==canon(lease)and issha(lease_sha)and sha(raw)==lease_sha,'external canonical lease pin');lo=dt.datetime.fromisoformat(lease['issued_utc']);hi=dt.datetime.fromisoformat(lease['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and 0<(hi-lo).total_seconds()<=900 and lo<=now()<hi,'root lease interval');self_sha=sha(P(__file__).read_bytes())
 expected=dict(schema='RAM_AG04_EARLY_PREFIX_PROOF_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=lease.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=self_sha,prior_receipt_pins=PIN,source_pins=SRC,cpu=lease.get('cpu'),max_cpu_threads=1,max_receipt_bytes=MAX_RECEIPT,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive=True,no_other_heavy_jobs=True,early_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(identical(lease,expected) and type(lease['lease_id'])is str and lease['lease_id'].startswith('DOT-') and strict(lease['cpu']) and lease['cpu']in os.sched_getaffinity(0),'exact root early proof lease');os.sched_setaffinity(0,{lease['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));deadline=time.monotonic()+(hi-now()).total_seconds();start=time.monotonic()
 last_fs_check=[-1.0]
 def guard():
  t=time.monotonic();need(now()<hi and t<deadline,'early proof deadline')
  if t-last_fs_check[0]>=1:
   fs=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));need(fs.f_bavail*fs.f_frsize>=3017867264+MAX_RECEIPT and mem>=1024**3,'live workspace/memory floor');last_fs_check[0]=t
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'new scoped receipt');f=Files(root,guard)
 ch=P(chess.__file__).resolve().parent;need(ch==root/'gen17-night/deps/chess'and chess.__version__=='1.11.2'and {x.name:sha(x.read_bytes())for x in ch.glob('*.py')}==CHESS,'exact independent python-chess dependency')
 allrefs,cfg,stats=pinned_inputs(f)
 def get(n):x=allrefs[BASE+'/'+n];return f.read(x['path'],x['sha256'],x['bytes'])
 chosen=lines(get('candidates.jsonl'));retained=lines(get('uniform40k-candidate.jsonl')); manifest=lines(get('games-manifest.jsonl'));sel=parse(get('selection.json'));rep=parse(get('REPORT.json'));audit=parse(get('FINAL-AUDIT.json'))
 need(len(chosen)==15258 and len(retained)==14176 and len(manifest)==1999 and sel['selected']==len(chosen)and sel['game_count']==N and sel['train_authorization']is False and rep['train_authorization']is False and audit['train_authorization']is False,'pinned selection/report count')
 need(get('teacher-fens.txt')==(''.join(x['fen']+'\n'for x in chosen)).encode(),'teacher FEN ordinal linkage');by=collections.defaultdict(dict);seen=set()
 for x in chosen:
  i,p=x['game_index'],x['ply'];k=x['network_symmetry_sha256'];need(set(x)==SAMPLE|EXTRA and strict(i)and 0<=i<N and i!=FALLBACK and strict(p)and p not in by[i]and k not in seen,'candidate row index/unique symmetry');by[i][p]=x;seen.add(k)
 mi={x['index']:x for x in manifest};need(len(mi)==len(manifest)and list(mi)==[i for i in range(N)if i!=FALLBACK],'exact manifest excludes only fallback1938')
 ledger=[];tot=collections.Counter();outcomes=collections.Counter()
 for i in range(N):
  name=f'games/games/{i:09d}.json';r=allrefs[BASE+'/'+name];g=parse(get(name));z=verify_game(g,cfg,i,by.get(i,{}),guard)
  if i!=FALLBACK:need(identical(mi[i],dict(index=i,sha256=r['sha256'],stats_sha256=stats[i]['sha256'],result=z['result'],termination=z['termination'])),'game manifest provenance')
  else:need(z['plies']==6 and z['samples']==z['selected_samples']==0,'fallback scope mismatch')
  ledger.append({**r,**z,'game_index':i,'fallback':i==FALLBACK});tot.update({k:z[k]for k in ('plies','samples','selected_samples','post_ply9_paths')});outcomes[z['result']]+=1
 need(tot['plies']==241257 and tot['samples']==74401 and tot['selected_samples']==15258,'raw aggregate discrepancy')
 labs=label_rows([get(f'labels-{i}.tsv')for i in range(6)],len(chosen));ex,nodes=linked_labels(chosen,labs,retained,guard);need(dict(ex)==rep['excluded_labels']and nodes==rep['actual_nodes']==610320000 and rep['label_inputs']==len(chosen)and rep['accepted_quarantined']==len(retained)and rep['candidate_sha256']==allrefs[BASE+'/uniform40k-candidate.jsonl']['sha256'] and rep['all_label_source_receipts']=={f'labels-{i}.tsv':allrefs[BASE+f'/labels-{i}.tsv']['sha256']for i in range(6)},'label report linkage')
 need(audit['all_rows_provenance_match']==len(retained)and audit['additional_full_game_replays_pass']==64,'previous partial audit link');f.close();need(leasepath.read_bytes()==raw,'lease changed')
 receipt=dict(schema='AG04_EARLY_2000_PREFIX_LINKAGE_RECEIPT_V1',scope=SCOPE,status='SCOPED_PREFIX_PROOF_REVIEW_PENDING',source_run=RUN,verifier_sha256=self_sha,root_lease_sha256=sha(raw),prior_receipt_pins=PIN,source_pins=SRC,actual_raw_games_replayed=N,raw_game_bytes=sum(x['bytes']for x in ledger),all_early_scoped_full_histories_legal=True,original_fallback_included=True,actual_path_plies=tot['plies'],post_ply9_path_records=tot['post_ply9_paths'],actual_sample_rows_linked=tot['samples'],selected_rows_linked=len(chosen),retained_label_rows_linked=len(retained),label_rows_linked=len(labs),label_exclusions=dict(ex),reported_teacher_nodes=nodes,teacher_recomputed=False,stats_metadata_only=True,stats_independent_metadata_receipts_bound=True,pack_repack_performed=False,prior_selection_policy_recomputed=False,outcomes=dict(outcomes),raw_file_ledger=ledger,raw_file_ledger_sha256=sha(canon(ledger)),linked_file_refs=[allrefs[k]for k in sorted(allrefs)if '/games/games/'not in k],all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,actual_source_generated=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 b=canon(receipt);receipt_sha=finish_receipt(f,leasepath,raw,out,b,root,guard);print(receipt_sha,flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--lease',type=P,required=True);a.add_argument('--lease-sha256',required=True);a.add_argument('--out',type=P,required=True);z=a.parse_args();run(z.root.resolve(strict=True),z.lease,z.lease_sha256,z.out)
