#!/usr/bin/env python3
"""Separate normal source scale charge. No labels/training. Exact R2 + both V3 prior scopes + current prior tests.
Lossless gzip immutable raw batches; four independent 1-CPU 32-game waves; exact replay-only verification.
"""
import argparse,collections,csv,gzip,hashlib,json,math,os,re,signal,sys,time
from pathlib import Path
import source_v3 as source
import source_v3_parallel as parallel
import label_v3 as l
PARALLEL_SHA='699c0d262aac11fe404f89a64e549553bc26a57dc66bbb52fed5c4e6c394c6f7';TECH_SHA='cb7652a9187bfce87b46ec751a77803b7ac36d7b285e8bef87f953fcfdc08679'
PROFILES={'scale30':(2600750000,72000,29952,7488,96*1024**2),'scale24':(2600850000,60000,24576,6144,80*1024**2)}

def encode_raw(m,rec):return gzip.compress(m.canon(rec)+b'\n',compresslevel=1,mtime=0)
def decode_raw(m,b):
 raw=gzip.decompress(b);r=json.loads(raw);m.need(raw==m.canon(r)+b'\n'and encode_raw(m,r)==b,'gzip exact lossless canonical byte verification');return r

def prior(root,r2review,r2receipt,r2proof,normal_receipt,special_receipt):
 import chess,chess.pgn
 m=source.load(root);m.need(l.sha(Path(parallel.__file__))==PARALLEL_SHA,'parallel source exact pin');f=m.refreeze(root,r2review,r2receipt);digest,base_known,test,path_hit,proof=m.load_exclusions(root,f);m.need(m.h(m.canon(proof))==f['expected_proof_sha256']==json.loads(r2proof.read_text())['exclusion_proof_sha256'],'R2 exact proof mismatch')
 refs={};keys=set();counts={};receipts={}
 def stamp(p):
  m.need(p.is_file()and not p.is_symlink(),'prior scope missing/symlink');name=str(p.relative_to(root));refs[name]=m.sha(p);return refs[name]
 def replay(moves,b=None,allplies=False):
  b=b if b is not None else chess.Board();n=0
  if allplies:keys.add(digest(b))
  for n,u in enumerate(moves,1):
   b.push_uci(u)
   if allplies or n>=10:keys.add(digest(b))
  return n,b
 for stream,receipt,seed,attempts in [('normal',normal_receipt,2600450000,18000),('special',special_receipt,2600550000,6000)]:
  d=root/'day25-expansion'/('agent05-v3-'+stream);r=json.loads(receipt.read_text());receipts[stream]=m.sha(receipt);m.need(r.get('independent_replay')is True and r.get('source_run')=='AG05-FRESH-V3-'+stream.upper()+'-20261225T2050Z'and r.get('status')in ('SOURCE_GATE_REVIEW_PENDING','SOURCE_GATE_BLOCK') and r.get('labels_authorized')is False and r.get('training_authorized')is False,'prior actual source independent receipt required '+stream)
  fs=[d/q for q in ('CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json')]+sorted(d.glob('RAW-*.json'));m.need(len(fs)==5+math.ceil(attempts/32)and not any(p.name.startswith('.pending-')for p in d.iterdir())and {p.name:stamp(p)for p in fs}==r['source_artifact_hashes'],'prior exact complete source artifact set '+stream)
  c=json.loads((d/'CONTRACT.json').read_text());m.need(c['source_only']is True and c['seed']==seed and c['attempts']==attempts and c['stream']==stream and not(c['training_authorized']or c['labels_authorized']),'prior true source contract scope')
  for q in l.readj(d/'HOLDOUT.jsonl')+l.readj(d/'JOBS.jsonl'):replay(q['moves_uci']);keys.update(q['suffix_keys'])
  for q in l.readj(d/'FROZEN-SOURCE-ROWS.jsonl'):keys.add(q['canonical_sha256'])
  ids=[];plies=0
  for p in fs[5:]:
   q=json.loads(p.read_text());raw=q['stdout_utf8'].encode();m.need(m.h(raw)==q['raw_stdout_sha256'],'prior raw SHA')
   for g in map(json.loads,raw.splitlines()):ids.append(g['index']);n,_=replay(g['moves']);plies+=n
  m.need(ids==list(range(seed,seed+attempts)),'prior exact game IDs/order');counts[stream]=dict(games=len(ids),plies=plies,status=r['status'])
 # If earlier dormant V2 source becomes present, stop for separate actual refreeze rather than omit paths.
 m.need(not (root/'day25-expansion/agent05-rare-fresh-source-v2').exists(),'new source V2 paths require separate refreeze')
 tech=root/'day25-expansion/agent05-v3/TECHNICAL-PATH-EXCLUSION.json';m.need(stamp(tech)==TECH_SHA,'technical fixture pin');tj=json.loads(tech.read_text());m.need(tj['source_training_test_eligible']is False,'technical scope');keys.update(k for q in tj['paths']for k in q['path_keys'])
 # Current local prior tests, including nonstandard PGN starts, raw TSV match logs, frozen TSV/JSONL openings.
 pgn_games=0;tsv_games=0;prior_plies=0
 for folder in ('day25-expansion','compute-coordinator-20261225','gen17-night','bt-feature-audit'):
  for p in sorted((root/folder).rglob('*.pgn')):
   stamp(p)
   with p.open()as fd:
    while True:
     g=chess.pgn.read_game(fd)
     if g is None:break
     m.need(not g.errors,'bad prior test PGN');b=g.board();n,_=replay((x.uci()for x in g.mainline_moves()),b,b.fen()!=chess.STARTING_FEN);pgn_games+=1;prior_plies+=n
  for p in sorted((root/folder).rglob('*games.tsv')):
   stamp(p);mp=p.with_name(p.name.replace('games.tsv','moves.tsv'));stamp(mp);groups=collections.defaultdict(list)
   for z in csv.DictReader(mp.open(),delimiter='\t'):groups[int(z['pair']),int(z['candidate_color'])].append(z)
   for g in csv.DictReader(p.open(),delimiter='\t'):
    _,b=replay(g['opening'].split());m.need(b.fen(en_passant='fen')==g['opening_fen'],'prior TSV opening FEN');keys.add(digest(b));color={'white':0,'black':1}[g['candidate_color']];rr=groups.pop((int(g['pair']),color),[]);m.need(len(rr)==int(g['plies']),'prior TSV full path incomplete');tsv_games+=1
    for ply,z in enumerate(rr):
     m.need(int(z['ply'])==ply and b.fen(en_passant='fen')==z['fen'],'prior TSV board mismatch');b.push_uci(z['move']);keys.add(digest(b));prior_plies+=1
   m.need(not groups,'prior orphan TSV paths require review')
  for p in sorted((root/folder).rglob('openings.tsv')):
   stamp(p)
   for line in p.open():
    z=line.rstrip('\n').split('\t');m.need(len(z)in (2,3),'prior opening TSV schema');fen,ms=z[-2:];_,b=replay(ms.split());m.need(b.fen(en_passant='fen')==fen,'prior opening TSV FEN');keys.add(digest(b))
 for p in sorted((root/'day25-expansion').rglob('*openings*.jsonl')):
  stamp(p)
  for q in l.readj(p):m.need('moves_uci'in q,'prior opening JSONL schema');replay(q['moves_uci']);keys.update(q.get('suffix_keys',[]))
 m.need(all(re.fullmatch('[0-9a-f]{64}',k)for k in keys),'canonical prior key format');return m,digest,lambda k:k in keys or base_known(k),set(test)|keys,path_hit,dict(schema='AG05_V3_SCALE_EXCLUSION_V1',r2_proof_sha256=f['expected_proof_sha256'],r2_receipt_sha256=m.sha(r2receipt),prior_source_receipts=receipts,prior_source_counts=counts,local_refs=refs,additional_keys=len(keys),additional_keys_sha256=m.h(m.canon(sorted(keys))),prior_pgn_games=pgn_games,prior_tsv_games=tsv_games,prior_test_plies=prior_plies,historical_unknowns=proof['missing'],global_historical_clearance=False)

def configure(m,profile):
 source.configure(m,'normal');m.SEED,m.ATTEMPTS,m.TRAIN,m.DEV,m.CAP=PROFILES[profile];m.RUN='AG05-V3-NORMAL-'+profile.upper()+'-20261225';m.FULL_CAP=(m.TRAIN+m.DEV+2*4096)*8192+16*1024**2

def memory_safe():
 with open('/proc/meminfo')as f:
  v={x.split(':')[0]:int(x.split()[1])*1024 for x in f if x.split(':')[0]in('MemAvailable',)}
 return v.get('MemAvailable',0)>=2*1024**3

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--profile',choices=PROFILES,required=True);p.add_argument('--mode',choices=('preflight','plan','execute','verify'),default='preflight');p.add_argument('--r2-review',type=Path);p.add_argument('--r2-receipt',type=Path);p.add_argument('--r2-proof',type=Path);p.add_argument('--normal-receipt',type=Path);p.add_argument('--special-receipt',type=Path);p.add_argument('--review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);m=source.load(root);configure(m,a.profile)
 if a.mode=='preflight':print(json.dumps(dict(profile=a.profile,train=m.TRAIN,dev=m.DEV,attempts=m.ATTEMPTS,**m.preflight(root,initial=True)),sort_keys=True));return
 m.need(a.mode in ('plan','verify')or bool(a.lease),'separate new source lease required');m.need(all((a.r2_review,a.r2_receipt,a.r2_proof,a.normal_receipt,a.special_receipt)),'exact prior proofs and BOTH complete V3 source receipts required');m,digest,known,test,path_hit,proof=prior(root,a.r2_review,a.r2_receipt,a.r2_proof,a.normal_receipt,a.special_receipt);configure(m,a.profile);out=root/'day25-expansion'/('agent05-v3-normal-'+a.profile)
 expected=dict(schema='AG05_AG07_V3_NORMAL_SCALE_REVIEW_V1',run=m.RUN,profile=a.profile,driver_sha256=m.sha(Path(__file__)),base_sha256=source.BASE_SHA,parallel_sha256=PARALLEL_SHA,exclusion_proof_sha256=m.h(m.canon(proof)),seed=m.SEED,attempts=m.ATTEMPTS,train=m.TRAIN,dev=m.DEV,source_cap=m.CAP,hard_actual_nodes=m.ATTEMPTS*(300*2500+20000),workers=4,pending_reserve=8*1024**2,source_only=True,source_generation_authorized=True,labels_authorized=False,training_authorized=False)
 if a.mode=='plan':print(json.dumps(dict(expected,source_generation_authorized=False,actual_preflight=m.preflight(root,initial=True)),sort_keys=True));return
 m.need(a.review is not None and json.loads(a.review.read_text())==expected,'separate exact scale source review required');m.need(a.mode=='verify' or (m.preflight(root,initial=True)['ok']and memory_safe()),'storage/memory hard gate');m.need(not (root/'day25-expansion'/('agent05-v3-normal-'+('scale24'if a.profile=='scale30'else'scale30'))).exists(),'other profile exists; new full path refreeze required, never fallback')
 fam=m.book(root);seen=set();hold=[]
 for arm,num in [('node',128),('time',256)]:
  for j in range(num):hold.append(dict(m.opening(m.SEED-10000+len(hold),fam[j%len(fam)],digest,known,seen,True),arm=arm,index=j))
 holdout=m.PathExclusions(seen|test,path_hit);jobs=[];seen=set()
 for i in range(m.SEED,m.SEED+m.ATTEMPTS):
  op=m.opening(i,fam[(i-m.SEED)%len(fam)],digest,lambda k:known(k)or k in holdout,seen,True);jobs.append(dict(index=i,moves_uci=op['moves_uci'],opening_key=op['opening_key'],suffix_keys=op['suffix_keys']))
 contract=dict(expected,review_sha256=m.sha(a.review),exclusions=proof,holdout_sha256=m.h(m.jl(hold)),jobs_sha256=m.h(m.jl(jobs)),global_historical_clearance=False,production_approved=False,champion_approved=False,compression='gzip1 mtime0 exact canonical raw bytes; no lossy fields omitted',full_history=True,prior_v3_reuse=False)
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 m.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no pending path')
 def immutable(name,buf):
  p=out/name;m.need(not p.is_symlink(),'symlink')
  if p.exists():m.need(p.read_bytes()==buf,'immutable mismatch '+name);return
  m.need(a.mode=='execute','missing immutable '+name);m.write_new(out,name,buf)
 immutable('CONTRACT.json',m.canon(contract)+b'\n');immutable('HOLDOUT.jsonl',m.jl(hold));immutable('JOBS.jsonl',m.jl(jobs))
 cmd=[str(root/'gen17-night/selfplay_equalgame_scout_realized_noteacher'),'--eval-file',str(root/'gen17-recovery/gen13-c0.bnn'),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5'];pool=collections.defaultdict(list);counts=collections.Counter();nodes=0;t=time.monotonic();missing=False;wave={};expect={f'RAW-{b:06d}.json.gz'for b in range(0,len(jobs),32)};m.need(all(p.name in expect for p in out.glob('RAW-*')),'unexpected raw batch')
 for b in range(0,len(jobs),32):
  name=f'RAW-{b:06d}.json.gz';p=out/name;subset=jobs[b:b+32];inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in subset).encode()
  if p.exists():
   m.need(not missing and not p.is_symlink(),'non-contiguous raw batches');rec=decode_raw(m,p.read_bytes());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();m.need(rec['batch']==b and rec['cmd']==cmd and rec['exit']==0 and rec['input_sha256']==m.h(inp) and rec['raw_stdout_sha256']==m.h(raw) and rec['stderr_sha256']==m.h(err)and rec['source_binary_sha256']==m.PINS['gen17-night/selfplay_equalgame_scout_realized_noteacher'],'raw receipt mismatch')
  else:
   missing=True;m.need(a.mode=='execute' and a.lease and time.monotonic()-t<7200 and memory_safe(),'lease/wall/memory hard stop');used=sum(p.stat().st_size for p in out.iterdir()if p.is_file())
   if b not in wave:
    starts=list(range(b,min(len(jobs),b+4*32),32));m.need(all(not (out/f'RAW-{k:06d}.json.gz').exists()for k in starts),'noncontiguous before wave');m.need(m.preflight(out,used,len(starts)*2**20)['ok'],'4x pending disk hard stop');m.need(nodes+sum(len(jobs[k:k+32])for k in starts)*(300*2500+20000)<=m.ATTEMPTS*(300*2500+20000),'4x node reserve');remaining=7200-(time.monotonic()-t);m.need(remaining>1,'wall reserve');inputs=[''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs[k:k+32]).encode()for k in starts];wave=dict(zip(starts,parallel.parallel_wave(cmd,inputs,timeout=min(90,remaining))))
   raw,err=wave.pop(b);rec=dict(batch=b,cmd=cmd,input_sha256=m.h(inp),raw_stdout_sha256=m.h(raw),stderr_sha256=m.h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),source_binary_sha256=m.PINS['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0)
  rs=list(map(json.loads,raw.splitlines()));m.need([q['index']for q in rs]==[j['index']for j in subset],'raw ordering')
  for q,j in zip(rs,subset):
   st,rr=m.replay(q,j['moves_uci'],digest,known,holdout);counts[st]+=1;nodes+=q['stats']['nodes_fast']+q['stats']['nodes_scout'];m.need(nodes<=m.ATTEMPTS*(300*2500+20000),'node hard stop')
   for r in rr:pool[r['split'],r['phase'],r['stm']].append(r)
  immutable(name,encode_raw(m,rec))
  if b%1024==0:print('attempts',b+len(subset),'counts',dict(counts),flush=True)
 owned,supply=m.source_supply(pool);rows,cells,selection=m.select(owned);immutable('PRESELECTION-SUPPLY.json',m.canon(supply)+b'\n');immutable('FROZEN-SOURCE-ROWS.jsonl',m.jl(rows));report=dict(m.quality(rows),run=m.RUN,profile=a.profile,cells=cells,selection=selection,supply_sha256=m.sha(out/'PRESELECTION-SUPPLY.json'),game_counts=dict(counts),actual_nodes=nodes,source_rows_sha256=m.sha(out/'FROZEN-SOURCE-ROWS.jsonl'),contract_sha256=m.sha(out/'CONTRACT.json'),source_only=True,prior_data_reuse=False);immutable('SOURCE-REPORT.json',m.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=a.mode=='verify',source_run=m.RUN,source_artifact_hashes={p.name:m.sha(p)for p in out.iterdir()if p.is_file()}),sort_keys=True))
if __name__=='__main__':
 def stop(signum,frame):raise KeyboardInterrupt('source stop')
 signal.signal(signal.SIGTERM,stop);main()
