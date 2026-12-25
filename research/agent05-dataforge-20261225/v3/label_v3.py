#!/usr/bin/env python3
"""V3 normal-only own Gen13 20k labels and BTDATA1 pack. No training.
Source receipt pinned out of band; independent verify replays full histories and exact raw batches.
"""
import argparse,collections,csv,hashlib,io,json,os,subprocess,sys,time
from pathlib import Path
GEN13='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'; NODES=20000; BATCH=128; RUN='AG05-V3-NORMAL-20K-LABEL-20261225'; SOURCE='AG05-FRESH-V3-NORMAL-20261225T2050Z'; CAP=64*1024**2
PINS={'gen17-recovery/gen13-c0.bnn':GEN13,'gen17-night/deep_teacher_history':'4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c','gen17-night/deep_teacher_history.cpp':'13a05a8a66de699523c39cc671a3bfe3d2a92819ea3cf65ef5c31fcf9105410e','gen17-pipeline-audit-20261225/tools/nnue_pack.py':'26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553'}
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def h(x):return hashlib.sha256(x).hexdigest()
def readj(p):return [json.loads(l)for l in p.open()]
def jl(rows):return b''.join(canon(x)+b'\n'for x in rows)
def preflight(path,used=0,add=0):
 s=os.statvfs(path);free=s.f_bavail*s.f_frsize;floor=max(2*1024**3,(s.f_blocks*s.f_frsize+9)//10);reserve=640*1024**2;required=floor+reserve+16*1024**2+max(CAP-used,0);return {'ok':used+add<=CAP and free>=required,'free':free,'required':required,'used':used,'cap':CAP}
def source_check(root,src,receipt,receipt_sha):
 import chess
 sys.path.insert(0,str(root/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
 need(sha(receipt)==receipt_sha,'independent source receipt SHA');r=json.loads(receipt.read_text())
 need(r.get('independent_replay')is True and r.get('source_run')==SOURCE and r.get('status')=='SOURCE_GATE_REVIEW_PENDING' and r.get('source_count_pass')is True and r.get('counts')=={'train':12000,'validation':3000},'actual independent normal source pass required')
 need(r.get('training_authorized') is False and r.get('labels_authorized') is False,'source receipt scope changed')
 paths=[src/n for n in ('CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json')]+sorted(src.glob('RAW-*.json'))
 need(len(paths)==5+((18000+31)//32),'complete immutable source batches')
 actual={p.name:sha(p)for p in paths if not p.is_symlink()};need(actual==r['source_artifact_hashes'],'source artifact hash changed')
 c=json.loads((src/'CONTRACT.json').read_text());need(c['schema']=='AG05_V3_SOURCE_ONLY_V1' and c['run']==SOURCE and c['stream']=='normal' and c['seed']==2600450000 and c['attempts']==18000 and c['source_only'] is True and not any(c[k]for k in ('training_authorized','labels_authorized','historical_clearance')),'source contract mismatch')
 report=json.loads((src/'SOURCE-REPORT.json').read_text());need(report['source_rows_sha256']==actual['FROZEN-SOURCE-ROWS.jsonl'] and report['contract_sha256']==actual['CONTRACT.json'] and report['supply_sha256']==sha(src/'PRESELECTION-SUPPLY.json'),'source report binding')
 rows=readj(src/'FROZEN-SOURCE-ROWS.jsonl');need(len(rows)==15000 and collections.Counter(q['split']for q in rows)=={'train':12000,'validation':3000},'source row count')
 need(len({q['id']for q in rows})==len(rows)==len({q['canonical_sha256']for q in rows}),'duplicate source rows');bygame=collections.defaultdict(list);gamesplits={}
 for q in rows:
  i=q['index'];need(2600450000<=i<2600468000 and gamesplits.setdefault(i,q['split'])==q['split'],'seed/split leakage');bygame[i].append(q)
 hold=readj(src/'HOLDOUT.jsonl');need(len(hold)==384,'frozen test panel');testkeys=set();testmeta=[]
 for q in hold:
  b=chess.Board();ks=[]
  for ply,u in enumerate(q['moves_uci'],1):b.push_uci(u);ks.append(digest(b))if ply>=10 else None
  need(ks==q['suffix_keys'] and not testkeys.intersection(ks),'test panel state/overlap');testkeys.update(ks)
  testmeta.append({'id':h(canon(['V3TEST',q['arm'],q['index'],ks[-1]])),'game_id':'test:'+q['arm']+':'+str(q['index']),'canonical_id':ks[-1],'state_id':h(canon(q['moves_uci'])),'split':'test','fresh':True,'protected':False,'source_scope':'V3_NORMAL','source_run':SOURCE,'independently_released':False})
 histories={};seen=set();pcount=0
 for f in paths[5:]:
  rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();need(h(raw)==rec['raw_stdout_sha256'],'source raw hash')
  for g in map(json.loads,raw.splitlines()):
   i=g['index'];need(i not in seen,'duplicate source game');seen.add(i)
   if i not in bygame:continue
   b=chess.Board();states={};ks=set()
   for ply,u in enumerate(g['moves'],1):
    need(not b.is_game_over(claim_draw=False),'game continued after terminal');b.push_uci(u);pcount+=1
    if ply>=10:ks.add(digest(b))
    if ply in {q['ply']for q in bygame[i]}:states[ply]=(b.fen(en_passant='fen'),digest(b),len(list(b.legal_moves)),b.is_check())
   need(not ks.intersection(testkeys),'whole game intersects current holdout')
   gsha=h(canon(g))
   for q in bygame[i]:
    pl=q['ply'];hist=g['moves'][:pl];fen,key,nlegal,check=states[pl];need(q['game_sha256']==gsha and q['history_sha256']==h(canon(hist)) and q['fen']==fen and q['canonical_sha256']==key and q['id']==h(canon([gsha,pl,key])) and nlegal>0 and not check,'true state/history binding');histories[q['id']]=hist
 need(set(histories)=={q['id']for q in rows} and len(seen)==18000,'complete source recovery');return rows,histories,testmeta,actual,c,pcount

def parse_labels(raw,entries,histories):
 import chess
 a=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));need(len(a)==len(entries),'teacher row count');out=[]
 for (i,q),z in zip(entries,a):
  need(set(z)=={'position','actual_nodes','depth','bestmove','score','search_ns'} and int(z['position'])==i,'teacher schema/order');nodes=int(z['actual_nodes']);depth=int(z['depth']);score=int(z['score']);ns=int(z['search_ns']);need(0<nodes<=NODES and depth>=0 and ns>=0,'teacher node cap/telemetry')
  b=chess.Board()
  for u in histories[q['id']]:b.push_uci(u)
  need(chess.Move.from_uci(z['bestmove'])in b.legal_moves,'teacher illegal bestmove')
  status='nonexact_or_depth' if nodes!=NODES or depth<2 else 'mate' if abs(score)>=31872 else 'accepted'
  out.append(dict(id=q['id'],status=status,actual_nodes=nodes,depth=depth,bestmove=z['bestmove'],score=score,search_ns=ns))
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('execute','verify','preflight'),default='preflight');p.add_argument('--source-receipt',type=Path);p.add_argument('--source-receipt-sha');p.add_argument('--label-review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);src=root/'day25-expansion/agent05-v3-normal';out=root/'day25-expansion/agent05-v3-normal-20k'
 if a.mode=='preflight':print(json.dumps(preflight(root)));return
 for name,d in PINS.items():need(sha(root/name)==d,'pin mismatch '+name)
 need(a.mode=='verify' or bool(a.lease),'exclusive label-only lease required');need(a.source_receipt and a.source_receipt_sha and a.label_review,'source receipt and label review required')
 expected={'schema':'AG05_AG07_V3_20K_LABEL_REVIEW_V1','run':RUN,'source_receipt_sha256':a.source_receipt_sha,'driver_sha256':sha(Path(__file__)),'teacher_nodes':NODES,'teacher_gen13_sha256':GEN13,'independent_source_gate_pass':True,'labels_only_authorized':True,'training_authorized':False}
 need(json.loads(a.label_review.read_text())==expected,'separate exact label-only review required')
 rows,histories,testmeta,sourcehash,c,pcount=source_check(root,src,a.source_receipt,a.source_receipt_sha)
 need(a.mode=='verify' or preflight(root)['ok'],'storage gate');need(not out.is_symlink(),'output symlink')
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 need(out.is_dir()and not any(f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no partial path')
 def immutable(name,buf):
  f=out/name;need(not f.is_symlink(),'file symlink')
  if f.exists():need(f.read_bytes()==buf,'immutable mismatch '+name);return
  need(a.mode=='execute','missing immutable '+name);used=sum(p.stat().st_size for p in out.iterdir()if p.is_file());need(preflight(out,used,len(buf))['ok'],'storage cap');tmp=out/('.pending-'+name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  need(tmp.read_bytes()==buf,'byte write check');os.link(tmp,f);tmp.unlink();fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd)
 contract=dict(schema='AG05_V3_20K_LABEL_ONLY_V1',run=RUN,source_receipt_sha256=a.source_receipt_sha,source_artifact_hashes=sourcehash,review_sha256=sha(a.label_review),driver_sha256=sha(Path(__file__)),pins=PINS,teacher_nodes=NODES,profile='fresh Gen13 complete legal history Search16 fixed MAX-A2 options',full_replayed_plies=pcount,minimum_admitted={'train':10112,'validation':2500},train_target=12000,dev_target=3000,wdl=255,clip=1000,training_authorized=False,production_approved=False,champion_approved=False,historical_clearance=False,unknown_historical_overlap=c['exclusions']['missing'])
 immutable('CONTRACT.json',canon(contract)+b'\n');immutable('TEST-METADATA.jsonl',jl(testmeta))
 # Freeze dev reference candidate IDs independently of 20k scores before labeling, one per game, target768.
 refs=[];refgames=set()
 for q in sorted((q for q in rows if q['split']=='validation'),key=lambda q:h(canon(['V3DEV200K',q['id']]))):
  if q['index'] in refgames:continue
  refs.append({'id':q['id'],'game_id':q['game_sha256'],'history_sha256':q['history_sha256']});refgames.add(q['index'])
  if len(refs)==768:break
 need(len(refs)>=512,'insufficient independent dev candidate games');immutable('DEV-REFERENCE-PLAN.jsonl',jl(refs))
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(NODES)];expected_files={f'RAW-{b:06d}.json'for b in range(0,len(rows),BATCH)};need(all(f.name in expected_files for f in out.glob('RAW-*.json')),'unexpected label batch')
 labels=[];missing=False;t=time.monotonic()
 for b in range(0,len(rows),BATCH):
  subset=list(enumerate(rows[b:b+BATCH],b));inp=''.join(str(i)+' '+' '.join(histories[q['id']])+'\n'for i,q in subset).encode();name=f'RAW-{b:06d}.json';f=out/name
  if f.exists():
   need(not missing,'noncontiguous raw batch');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();need(rec['batch']==b and rec['cmd']==cmd and rec['input_sha256']==h(inp) and rec['raw_sha256']==h(raw) and rec['stderr_sha256']==h(err) and rec['exit']==0,'raw receipt mismatch')
  else:
   missing=True;need(a.mode=='execute' and time.monotonic()-t<3600 and preflight(out,sum(p.stat().st_size for p in out.iterdir()if p.is_file()),2**20)['ok'],'label lease/time/storage gate');s=subprocess.run(cmd,input=inp,capture_output=True,timeout=180,env={**os.environ,'OMP_NUM_THREADS':'1'});need(s.returncode==0 and len(s.stdout)<=2**20 and len(s.stderr)<=65536,'systemic teacher failure');raw=s.stdout;err=s.stderr;rec=dict(batch=b,cmd=cmd,input_sha256=h(inp),raw_sha256=h(raw),stderr_sha256=h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),exit=s.returncode)
  labels.extend(parse_labels(raw,subset,histories));immutable(name,canon(rec)+b'\n')
  if b%1024==0:print('labels',len(labels),flush=True)
 need(len(labels)==len(rows),'all labels accounted');nodes=sum(z['actual_nodes']for z in labels);need(nodes<=len(rows)*NODES,'hard node cap');immutable('LABELS.jsonl',jl(labels))
 sys.path.insert(0,str(root/'gen17-pipeline-audit-20261225/tools'));import nnue_pack as pk;import chess
 report=collections.Counter();records={'train':bytearray(),'validation':bytearray()};bindings=[];history_sidecar=[];seen=set()
 # Validation first for any network-visible duplicate; earlier source canonical should already prevent these.
 for q,z in sorted(zip(rows,labels),key=lambda p:p[0]['split']!='validation'):
  need(q['id']==z['id'],'label binding');sp=q['split']
  if z['status']!='accepted':report[sp+':'+z['status']]+=1;continue
  hist=histories[q['id']];board=chess.Board()
  for u in hist:board.push_uci(u)
  score=max(-1000,min(1000,z['score']));record=pk.pack_board(board,score,255,q['index']);k=pk.network_key(record)
  if k in seen:report[sp+':network_duplicate']+=1;continue
  seen.add(k);u=pk.unpack_record(record);need(u['pieces']==board.piece_map() and u['game_index']==q['index'] and u['score_cp']==score and u['wdl']==255 and u['stm']==int(not board.turn),'exact BTDATA1 record');records[sp].extend(record)
  bindings.append(dict(id=q['id'],game_id=q['game_sha256'],game_index=q['index'],canonical_id=q['canonical_sha256'],state_id=q['history_sha256'],split=sp,source_scope='V3_NORMAL',source_run=SOURCE,independently_released=False,fresh=True,protected=False,actual_nodes=NODES,label_exact=True,teacher_gen13_sha256=GEN13,record_sha256=h(record)))
  history_sidecar.append(dict(id=q['id'],game_sha256=q['game_sha256'],game_index=q['index'],split=sp,history_moves=hist,true_fen=q['fen'],canonical_sha256=q['canonical_sha256'],history_sha256=q['history_sha256'],raw_cp=z['score'],label_cp=score,actual_nodes=NODES,bestmove=z['bestmove']))
 packcounts={s:len(b)//32 for s,b in records.items()};files=[]
 for sp,rec in records.items():
  name=sp+'-000.btd';immutable(name,bytes(rec));files.append(dict(file=name,split=sp,rows=packcounts[sp],sha256=sha(out/name)))
 immutable('ROW-BINDINGS.jsonl',jl(bindings+testmeta));immutable('FULL-HISTORY.jsonl',jl(history_sidecar));manifest=dict(schema=pk.SCHEMA,format='BTDATA1',record_bytes=32,label_source='own_gen13',dedup='network',rows=packcounts,files=files,research_only=True,production_gate_approved=False,champion_approved=False,source_scope='V3_NORMAL',source_run=SOURCE,teacher_nodes=NODES,teacher_gen13_sha256=GEN13,wdl_lambda=0,source_contract_sha256=sha(out/'CONTRACT.json'));immutable('manifest.json',canon(manifest)+b'\n');need(pk.verify_pack(out)['rows']==packcounts,'pack verify')
 need(sum(packcounts.values())+sum(report.values())==len(rows),'rejection accounting');gate=dict(schema='AG05_V3_LABEL_PACK_PRE_ADMISSION_V1',run=RUN,status='LABEL_PACK_REVIEW_PENDING' if packcounts['train']>=10112 and packcounts['validation']>=2500 else 'LABEL_PACK_BLOCK',rows=packcounts,excluded=dict(report),actual_nodes=nodes,contract_sha256=sha(out/'CONTRACT.json'),manifest_sha256=sha(out/'manifest.json'),row_bindings_sha256=sha(out/'ROW-BINDINGS.jsonl'),full_history_sha256=sha(out/'FULL-HISTORY.jsonl'),test_receipt_sha256=sha(out/'TEST-METADATA.jsonl'),new_dev_reference_plan_sha256=sha(out/'DEV-REFERENCE-PLAN.jsonl'),new_dev_reference_actual_frozen=False,source_receipt_sha256=a.source_receipt_sha,training_authorized=False,protected_test_used=False,production_approved=False,champion_approved=False,global_historical_clearance=False)
 immutable('LABEL-GATE-PRE-ADMISSION.json',canon(gate)+b'\n');print(json.dumps(dict(gate,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':main()
