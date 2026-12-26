#!/usr/bin/env python3
"""Independent early raw/sampled/archived-label proof; never invokes source producer or teacher."""
import argparse,collections as C,csv,datetime as dt,hashlib,io,json,os,pathlib,random,resource,stat,struct,time
import chess
P=pathlib.Path
BASE='bt-feature-audit/dot-40k-candidate-01'
LEDGER='day25-expansion/agent05-quarantine-outer-inventory'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='AG04_EARLY_2000_PREFIX_LINKAGE_V1'
PRODUCER='903d6a83a14f64b05df2648507a2f702d30bd47ab893196c7337bef8642505f1'
PINS={'OUTER-B1-B5-INTEGRATED-LEDGER.json':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','E110-B5-ACTUAL.json':'1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10','E110-B5-AG07-ACTUAL.json':'339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2','E111-B6-ACTUAL.json':'8c2174047c884e5a256d2e5524ea6c53634a0e5048389731feda18589231637a','E111-B6-AG07-ACTUAL.json':'d8493695c7089282edd386aa1ed86bad614e07d41415796eebb16799c9ab54ab','B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json':'5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f','E110-TELEMETRY-AG07-RETRY-ACTUAL.json':'c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915','E110-EARLY-MANIFEST-AG07-ACTUAL.json':'733e0aae16f71477aee962be839b5d917ab96066047060a26a2a5a21851cb46f'}
SRC={'bt-feature-audit/dot-40k-candidate-01/prepare.py': '5d702a8b91d3c7d767f229a1d1762e1d0379c7bf0cbc78b9426108eebcdb4457', 'bt-feature-audit/dot-40k-candidate-01/label.py': 'c61944facafa945e60427634e636ae83bc609e3d556e6efb6b5d60b43c87954b', 'bt-feature-audit/dot-40k-candidate-01/final-audit.py': '96c5c7aa83c0c991686746a5922efb6fc0db56e279543df0ff6dc10dc88fe215', 'bt-feature-audit/dot-40k-candidate-01/games/config.json': '188713dddee78e7f0565319486b9f2465f30ad84f413bf60626986145de025ec', 'bt-feature-audit/dot-40k-candidate-01/games/native.json': '093ca5c3104185309c036518f9371f61c842df27f8f3983a112b7023a98f232a', 'bt-feature-audit/dot-40k-candidate-01/SHA256SUMS': 'ba2bd124cb91246039a7cdd707518722749a6961f0c59e377f91d02dce86b821', 'kaggle-pilot-source/tools/nnue_data.py': '245c0d4c46c121b5607221a51c3ac36a0e4eb51f3c2b605da04016afce022df1', 'kaggle-pilot-source/tools/nnue_datagen_native.py': 'c5f2eb5ee52481ce730987855316f14b2352271737d1e9271380f9b0ea300ad5', 'bt-feature-audit/asp-kaggle-source/opening_keys.py': '367b0951f4a51b54b1028bb0c28da6ae2a82f35ad8b22ecf34a74984c6f829b2', 'bt-feature-audit/dot-hardware-bench/direct.cpp': 'f64b50802d5c4c3845821dd3bf9a71676d810484dbc821ca06fc6c9c4e7f8bff'}
CHESS={'__init__.py': '1fde6a8e932508d14b31f6a584497b49c2969fc3c7cdc675347f819f0d667a5b', 'engine.py': '40a1407749ea43b4ed3174f0603e0316a9c971b8943113fbea5be47c82bde22b', 'gaviota.py': '2ba4d8ebceb5538e52ace325dfbd71358596c52b4799911c77fe666b79df164d', 'pgn.py': '0e280ee44cb3c27cde903c40fe166419df71a030b05793c63f3e0ffffd6ff0c4', 'polyglot.py': '8dc20733bdc1297a9e8993a76737ba4f328a99185ae94b311ddbb5342fce32fc', 'svg.py': '32840c66e33bf55ea2de49eadc856d45dc3cd661b87a0a1ea99d8b6c3b143b99', 'syzygy.py': 'e10e74b0b8174e85428945a975dfc2d67f521c6c5d941e998bdfca26f9ebf754', 'variant.py': 'fc0b384707fc9ffb9348c4683fc430ee4ed5b601d9cc40cf7fc5ecda2d9cc431'}
CFG_SHA='188713dddee78e7f0565319486b9f2465f30ad84f413bf60626986145de025ec'
def req(x,m):
 if not x:raise ValueError(m)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(b):
 def hook(xs):
  d={}
  for k,v in xs:req(k not in d,'duplicate key');d[k]=v
  return d
 def bad(x):raise ValueError('nonfinite JSON')
 return json.loads(b,object_pairs_hook=hook,parse_constant=bad)
def rows(b):req(b.endswith(b'\n'),'unterminated rows');return [decode(x)for x in b.splitlines()]
def stamp(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
class Reader:
 def __init__(self,root,guard):self.root=root;self.guard=guard;self.seen={}
 def path(self,n):
  p=self.root/n;req(type(n)is str and not P(n).is_absolute() and '..' not in P(n).parts and p.resolve()==p and p.is_file(),'safe path');return p
 def read(self,n,h,size=None):
  self.guard();p=self.path(n);s=stamp(p.stat());req(stat.S_ISREG(s[2]) and s[3]<=16*2**20 and (size is None or s[3]==size),'bounded input')
  fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as f:
   req(stamp(os.fstat(f.fileno()))==s,'input drift');b=f.read(s[3]+1);req(stamp(os.fstat(f.fileno()))==s,'fd drift')
  req(len(b)==s[3] and sha(b)==h and stamp(p.stat())==s,'exact SHA/size');req(self.seen.setdefault(n,s)==s,'prior read identity drift');return b
 def terminal(self):
  self.guard();req(all(stamp(self.path(n).stat())==s for n,s in self.seen.items()),'terminal identity drift')
def canonical25(b):
 # Independently transform square/color coordinates, not Board.transform.
 candidates=[]
 for horizontal,mirror in ((0,0),(7,0),(0,56),(7,56)):
  pairs=sorted((sq^horizontal^mirror,(0 if (p.color ^ bool(mirror)) else 6)+p.piece_type-1)for sq,p in b.piece_map().items())
  occ=sum(1<<sq for sq,_ in pairs);bits=sum(code<<(4*i) for i,(_,code) in enumerate(pairs))
  candidates.append(occ.to_bytes(8,'little')+bits.to_bytes(16,'little')+bytes([int(not (b.turn ^ bool(mirror)))]))
 return min(candidates)
def game(g,cfg,i,selected,guard):
 req(set(g)=={'schema','index','engine_name','config_sha256','moves','samples','result','termination'} and type(g['schema'])is int and g['schema']==1 and type(g['index'])is int and g['index']==i and g['engine_name'].lower().startswith('blackthink') and g['config_sha256']==sha(canon(cfg)),'game identity')
 moves=g['moves'];samples=g['samples'];req(type(moves)is list and len(moves)<=cfg['max_plies'] and type(samples)is list,'game bounds')
 expect=range(cfg['random_plies'],len(moves),cfg['sample_every']);req([s['ply']for s in samples]==list(expect) and all(type(s['ply'])is int and set(s)=={'ply','fen','position_id','score_cp','mate','bestmove'} for s in samples),'sample identities')
 by={s['ply']:s for s in samples};req(set(selected)<=set(by) and len(selected)<=8,'selected sample cap')
 b=chess.Board();rng=random.Random(int(sha(f'{cfg["seed"]}:game:{i}'.encode())[:16],16));hd=hashlib.sha256();path_n=0
 for j,u in enumerate(moves):
  guard();req(not b.is_game_over(claim_draw=True),'postterminal move');m=chess.Move.from_uci(u);req(m.uci()==u and m in b.legal_moves,'illegal UCI')
  if j<cfg['random_plies']:req(m==rng.choice(sorted(b.legal_moves,key=chess.Move.uci)),'seeded random prefix')
  if j in by:
   x=by[j];fen=b.fen();req(x['fen']==fen and x['position_id']==sha(' '.join(fen.split()[:5]).encode()) and x['bestmove']==u,'sample FEN/state/id/move')
   cp,mt=x['score_cp'],x['mate'];req((cp is None or type(cp)is int) and (mt is None or type(mt)is int) and (cp is None or mt is None),'sample score type')
   if j in selected:
    result=g['result'];w={'1-0':1.,'0-1':0.,'1/2-1/2':.5,'*':None}[result];wr=w if w is None or b.turn else 1.-w
    n=b.occupied.bit_count();y={**x,'game_index':i,'split':'validation' if int(sha(f'{cfg["seed"]}:split:{i}'.encode())[:16],16)%100<10 else 'train','result_stm':wr,'phase':'endgame'if n<=12 else 'middlegame'if n<=24 else 'opening','network_symmetry_sha256':sha(canonical25(b))}
    req(canon(y)==canon(selected[j]) and b.fullmove_number>=10 and not b.is_check() and not b.is_capture(m) and not m.promotion and mt is None and type(cp)is int and abs(cp)<=1000,'selected intrinsic/source row')
  b.push(m)
  if j>=9:hd.update(canonical25(b));path_n+=1
 o=b.outcome(claim_draw=True);req((o is not None or len(moves)==cfg['max_plies']) and (g['result'],g['termination'])==((o.result(),o.termination.name)if o else ('*','PLY_LIMIT')),'terminal result')
 return dict(plies=len(moves),samples=len(samples),selected_samples=len(selected),post_ply9_paths=path_n,ordered_25B_paths_sha256=hd.hexdigest(),result=g['result'],termination=g['termination'])
def labels(batches,selected,retained,guard):
 data={}
 for j,blob in enumerate(batches):
  req(blob.endswith(b'\n'),'TSV newline');r=csv.DictReader(io.StringIO(blob.decode()),delimiter='\t');req(r.fieldnames==['position','actual_nodes','depth','bestmove','score','search_ns'],'TSV schema')
  for x in r:
   idx=int(x['position']);req(set(x)==set(r.fieldnames) and all(type(z)is str for z in x.values()) and idx%6==j and 0<=idx<len(selected) and idx not in data and int(x['search_ns'])>=0,'TSV ordinal');data[idx]=x
 req(len(data)==len(selected),'all labels');accepted=[];ex=C.Counter();nodes=0
 for i,x in enumerate(selected):
  guard();r=data[i];n=int(r['actual_nodes']);d=int(r['depth']);score=int(r['score']);m=chess.Move.from_uci(r['bestmove']);board=chess.Board(x['fen']);req(m in board.legal_moves and m.uci()==r['bestmove'],'archived label legal move');nodes+=n
  bad='invalid_node_budget' if not 0<n<=40000 else 'no_completed_depth' if d<1 else 'teacher_mate' if abs(score)>=31872 else 'teacher_large_score' if abs(score)>1000 else 'teacher_tactical_bestmove' if board.is_capture(m) or m.promotion else None
  if bad:ex[bad]+=1
  else:accepted.append(dict(x,source_score_cp=x['score_cp'],source_bestmove=x['bestmove'],score_cp=score,bestmove=m.uci(),teacher_actual_nodes=n,teacher_depth=d,teacher_requested_nodes=40000))
 req(canon(accepted)==canon(retained),'exact ordered retained labels')
 return dict(ex),nodes
def now():return dt.datetime.now(dt.timezone.utc)
def main():
 a=argparse.ArgumentParser()
 for k in ['root','producer','producer-lease','producer-receipt','verification-lease','verification-lease-sha256','out']:a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve();leasepath=P(q.verification_lease);lb=leasepath.read_bytes();req(sha(lb)==q.verification_lease_sha256,'external exact lease');l=decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0) and lo<=now()<hi and 0<(hi-lo).total_seconds()<=900,'current independent lease')
 def file(n):f=root/n;req(f.resolve()==f and f.is_file()and f.stat().st_size<=2*2**20,'bounded pinned evidence');return f.read_bytes()
 pb=file(q.producer_receipt);plb=file(q.producer_lease);req(sha(file(q.producer))==PRODUCER,'exact producer code');p=decode(pb);pl=decode(plb);selfsha=sha(P(__file__).read_bytes())
 expected=dict(schema='RAM_AG07_EARLY_PREFIX_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,producer_sha256=PRODUCER,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_early_prefix_process=True,exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_early_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact root lease/CPU')
 resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(900,901));t=time.monotonic();deadline=t+(hi-now()).total_seconds()
 last=[-1.]
 def guard():
  clock=time.monotonic();req(now()<hi and clock<deadline,'deadline')
  if clock-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'))
   req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage floor');last[0]=clock
 f=Reader(root,guard);req(p['schema']=='AG04_EARLY_2000_PREFIX_LINKAGE_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_PREFIX_PROOF_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER and pl['verifier_sha256']==PRODUCER and p['prior_receipt_pins']==PINS==pl['prior_receipt_pins'],'exact producer receipt identity')
 for k in ['teacher_recomputed','pack_repack_performed','prior_selection_policy_recomputed','all_prior_coverage_complete','candidate_wholepath_intersection_completed','actual_source_generated','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance']:req(p[k]is False,'producer scope '+k)
 req(p['all_early_scoped_full_histories_legal']is True and p['original_fallback_included']is True,'producer legal scope')
 req(p['source_pins']==pl['source_pins']==SRC and SRC[BASE+'/games/config.json']==CFG_SHA,'actual source config pins')
 for n,h in SRC.items():f.read(n,h)
 ch=P(chess.__file__).resolve().parent;req(ch==root/'gen17-night/deps/chess' and chess.__version__=='1.11.2' and {x.name for x in ch.glob('*.py')}==set(CHESS),'pinned chess package')
 for n,h in CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 docs={n:decode(f.read(LEDGER+'/'+n,h))for n,h in PINS.items()};o=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];idx={x['path']:x for x in o['files']};req(len(idx)==11514 and o['all_scoped_b1_b5_byte_digests_independently_verified']is True,'prior ledger')
 raw={};allrefs={}
 for tag,count in [('E110-B5',2384),('E111-B6',11)]:
  d=docs[tag+'-ACTUAL.json'];a=docs[tag+'-AG07-ACTUAL.json'];req(a['producer_receipt_sha256']==PINS[tag+'-ACTUAL.json'] and a['independent_exact_file_digest_equality']is True and d['files_sha256']==a['files_sha256']==sha(canon(d['files'])) and len(d['files'])==count,'exact prior pair')
  for x in d['files']:
   r={k:x[k]for k in ('path','sha256','bytes')};n=r['path']
   if tag=='E111-B6':allrefs[n]=r
   elif n.startswith(BASE+'/games/games/'):raw[n]=r;req((idx[n]['sha256'],idx[n]['bytes'])==(r['sha256'],r['bytes']),'prior raw identity')
 req(set(raw)=={BASE+f'/games/games/{i:09d}.json'for i in range(2000)} and sum(x['bytes']for x in raw.values())==16899613,'exact early raw membership')
 req({str(x.relative_to(root))for x in (root/BASE/'games/games').iterdir()}==set(raw),'actual raw path set')
 for n in ('teacher-fens.txt','games-manifest.jsonl'):
  x=idx[BASE+'/'+n];allrefs[x['path']]={k:x[k]for k in ('path','sha256','bytes')}
 req(len(allrefs)==13 and p['linked_file_refs']==[allrefs[n]for n in sorted(allrefs)],'exact linked file refs')
 def get(n):x=allrefs[BASE+'/'+n];return f.read(x['path'],x['sha256'],x['bytes'])
 cfg=decode(f.read(BASE+'/games/config.json',CFG_SHA));selected=rows(get('candidates.jsonl'));retained=rows(get('uniform40k-candidate.jsonl'));manifest=rows(get('games-manifest.jsonl'));sel=decode(get('selection.json'));rep=decode(get('REPORT.json'));audit=decode(get('FINAL-AUDIT.json'))
 req((len(selected),len(retained),len(manifest))==(15258,14176,1999) and sel['selected']==15258 and sel['game_count']==2000 and all(x['train_authorization']is False for x in (sel,rep,audit)),'historical counts')
 req(get('teacher-fens.txt')==''.join(x['fen']+'\n'for x in selected).encode(),'FEN ordinal')
 by=C.defaultdict(dict);seen=set()
 for x in selected:
  i,j=x['game_index'],x['ply'];k=x['network_symmetry_sha256'];req(type(i)is int and 0<=i<2000 and i!=1938 and type(j)is int and j not in by[i] and k not in seen,'selected identities');by[i][j]=x;seen.add(k)
 ti=docs['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'];mi=docs['E110-EARLY-MANIFEST-AG07-ACTUAL.json'];td=docs['B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json'];req(ti['all_stats_byte_sha_equal']is True and ti['all_raw_game_digest_links_exact']is True and ti['stats_files_sha256']==td['files_sha256']==sha(canon(td['files'])) and mi['all_manifest_game_stats_digest_index_equal']is True and mi['absent_fallback_raw_index']==1938 and mi['absent_fallback_raw_retained']is True,'independent telemetry and manifest proof')
 stats={x['game_index']:x for x in td['files']if x['path'].startswith(BASE+'/games/stats/')};mm={x['index']:x for x in manifest};req(set(stats)==set(range(2000)) and list(mm)==[i for i in range(2000)if i!=1938],'manifest exact indices')
 ledger=[];tot=C.Counter();outcomes=C.Counter()
 for i in range(2000):
  n=BASE+f'/games/games/{i:09d}.json';r=raw[n];x=stats[i];req((x['game_raw_path'],x['game_raw_sha256'],x['game_raw_bytes'])==(n,r['sha256'],r['bytes']),'stats exact raw link')
  g=decode(f.read(n,r['sha256'],r['bytes']));z=game(g,cfg,i,by.get(i,{}),guard)
  if i==1938:req(z['plies']==6 and z['samples']==z['selected_samples']==0,'fallback preserved')
  else:req(canon(mm[i])==canon(dict(index=i,sha256=r['sha256'],stats_sha256=x['sha256'],result=z['result'],termination=z['termination'])),'manifest raw link')
  ledger.append({**r,**z,'game_index':i,'fallback':i==1938});tot.update({k:z[k]for k in ('plies','samples','selected_samples','post_ply9_paths')});outcomes[z['result']]+=1
 req(ledger==p['raw_file_ledger'] and sha(canon(ledger))==p['raw_file_ledger_sha256'],'independent full raw ledger equality')
 req((tot['plies'],tot['samples'],tot['selected_samples'])==(241257,74401,15258) and dict(outcomes)==p['outcomes'] and (p['actual_raw_games_replayed'],p['actual_path_plies'],p['actual_sample_rows_linked'],p['selected_rows_linked'],p['retained_label_rows_linked'],p['label_rows_linked'],p['raw_game_bytes'])==(2000,241257,74401,15258,14176,15258,16899613) and tot['post_ply9_paths']==p['post_ply9_path_records'],'historical totals')
 ex,nodes=labels([get(f'labels-{i}.tsv')for i in range(6)],selected,retained,guard);req(ex==rep['excluded_labels']==p['label_exclusions'] and nodes==rep['actual_nodes']==p['reported_teacher_nodes']==610320000 and audit['all_rows_provenance_match']==len(retained),'label totals')
 f.terminal();req(leasepath.read_bytes()==lb,'lease drift')
 out=P(q.out);req(out.parent.resolve().is_relative_to(root) and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_EARLY_2000_PREFIX_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,status='SCOPED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',agent='AG07',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,raw_file_ledger_sha256=sha(canon(ledger)),actual_raw_games_replayed=2000,actual_path_plies=tot['plies'],actual_sample_rows_linked=tot['samples'],selected_rows_linked=len(selected),retained_label_rows_linked=len(retained),exact_independent_raw_ledger_equality=True,exact_archived_label_linkage=True,original_fallback_included=True,teacher_recomputed=False,prior_selection_policy_recomputed=False,all_prior_coverage_complete=False,candidate_intersection_completed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-t)
 b=canon(receipt);req(len(b)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(b);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==b,'readback');f.terminal();req(leasepath.read_bytes()==lb,'late lease drift');guard();print(sha(b))
if __name__=='__main__':main()
