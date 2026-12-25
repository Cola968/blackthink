#!/usr/bin/env python3
"""E094 conditional independent fixed-node paired panel freeze. No engine matches.
All opening choices score-blind except separately fixed original Gen13 neutral scout.
No generation unless actual both-seed/both-contrast dev PASS and independent reviewed lease.
"""
import argparse,collections,csv,hashlib,io,json,os,subprocess,sys,time
from pathlib import Path
import source_v3 as source
import label_v3 as l
RUN='AG05-E094-INDEPENDENT-PAIRED-PANELS-20261225';PANELS=('seed79_vs20','seed79_vsGen13','seed83_vs20','seed83_vsGen13');PAIRS=64;CANDIDATES=512;SEED=2600640000;SCOUT=20000;MATCH_NODES=20000;CAP=12*1024**2
SCREEN_BINARY_SHA='60131653c708cad9a599c71cf92ae2f711453d066b4c9b989642bcc39c1a56d5'
SCREEN_SOURCE_SHA='3a7daa1af27c06d9b1a05142eaffe85de2c7b6623ee6c78c2ea2078b29c52080'
TECH_SHA='cb7652a9187bfce87b46ec751a77803b7ac36d7b285e8bef87f953fcfdc08679'

def check_dev(path,sha,plan_sha):
 l.need(l.sha(path)==sha,'actual dev gate hash');r=json.loads(path.read_text());l.need(r.get('overall_pass') is True and r.get('dev_rows')==r.get('dev_games')==716 and r.get('plan_sha256')==plan_sha,'actual both seed/contrast dev gate PASS required')
 l.need(set(r['contrasts'])=={'matched20k','original_Gen13'},'exact contrasts missing')
 for name,c in r['contrasts'].items():l.need(c.get('gate')is True and c['pooled_game_cluster_95ci'][1]<0 and [q['seed']for q in c['seed_results']]==[79,83]and all(q.get('gate')is True for q in c['seed_results']),'both contrast seed PASS '+name)
 return r

def prior_exclusions(root,r2review,r2receipt,r2proof,source_receipt):
 """Recompute actual R2 proof and exact independent V3 normal full raw paths; extend local test inventory."""
 import chess,chess.pgn
 m=source.load(root);freeze=m.refreeze(root,r2review,r2receipt);digest,base_known,test,path_hit,proof=m.load_exclusions(root,freeze);l.need(m.h(m.canon(proof))==freeze['expected_proof_sha256']==json.loads(r2proof.read_text())['exclusion_proof_sha256'],'R2 exact proof mismatch')
 refs={};keys=set();games=0;plies=0;prior_pgn_games=0;prior_pgn_plies=0
 def own(p):return any(k in p.parts for k in ('E094-INDEPENDENT-PANELS','E094-INDEPENDENT-MATCHES'))
 def stamp(p):
  l.need(p.is_file()and not p.is_symlink(),'missing/symlink exclusion');key=str(p.relative_to(root));refs[key]=l.sha(p);return refs[key]
 def replay(moves,nonstandard=False,board=None):
  b=board if board is not None else chess.Board()
  if nonstandard:keys.add(digest(b))
  count=0
  for n,u in enumerate(moves,1):
   b.push_uci(u);count+=1
   if nonstandard or n>=10:keys.add(digest(b))
  return count
 # Exact V3 normal independently verified source incl every actual raw game (censored/rejected too).
 n=root/'day25-expansion/agent05-v3-normal';r=json.loads(source_receipt.read_text());l.need(r.get('independent_replay')is True and r.get('source_run')==l.SOURCE and r.get('status')=='SOURCE_GATE_REVIEW_PENDING','V3 source actual independent pass')
 srcfiles=[n/q for q in ('CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json')]+sorted(n.glob('RAW-*.json'));l.need({p.name:stamp(p)for p in srcfiles}==r['source_artifact_hashes'],'V3 independent artifact pins');l.need(len(srcfiles)==568 and not any(p.name.startswith('.pending-')for p in n.iterdir()),'complete V3 raw source')
 for q in l.readj(n/'HOLDOUT.jsonl')+l.readj(n/'JOBS.jsonl'):
  replay(q['moves_uci']);keys.update(q['suffix_keys'])
 for q in l.readj(n/'FROZEN-SOURCE-ROWS.jsonl'):keys.add(q['canonical_sha256'])
 ids=[]
 for p in srcfiles[5:]:
  raw=json.loads(p.read_text());blob=raw['stdout_utf8'].encode();l.need(l.h(blob)==raw['raw_stdout_sha256'],'V3 raw stdout hash')
  for g in map(json.loads,blob.splitlines()):ids.append(g['index']);games+=1;plies+=replay(g['moves'])
 l.need(ids==list(range(2600450000,2600468000)),'V3 raw game sequence')
 # Fail closed if separate rare/current V2 source materializes before panel. Needs fresh explicit full exclusion review.
 for rel in ('day25-expansion/agent05-v3-special','day25-expansion/agent05-rare-fresh-source-v2'):
  l.need(not (root/rel).exists(),'new source scope requires full path inventory refreeze '+rel)
 tech=root/'day25-expansion/agent05-v3/TECHNICAL-PATH-EXCLUSION.json';l.need(stamp(tech)==TECH_SHA,'technical fixture exact manifest');tj=json.loads(tech.read_text());l.need(tj['source_training_test_eligible']is False,'technical scope');keys.update(k for q in tj['paths']for k in q['path_keys'])
 # Existing all local PGNs in authorized project paths, not just older pinned refs. Nonstandard starts exclude every ply.
 for folder in ('day25-expansion','compute-coordinator-20261225','gen17-night','bt-feature-audit'):
  for p in sorted((root/folder).rglob('*.pgn')):
   if own(p):continue
   stamp(p)
   with p.open()as f:
    while True:
     g=chess.pgn.read_game(f)
     if g is None:break
     l.need(not g.errors,'invalid actual prior test PGN '+str(p));b=g.board();nonstandard=b.fen()!=chess.STARTING_FEN;prior_pgn_games+=1
     if nonstandard:keys.add(digest(b))
     for ply,mv in enumerate(g.mainline_moves(),1):
      l.need(mv in b.legal_moves,'prior PGN illegal move');b.push(mv);prior_pgn_plies+=1
      if nonstandard or ply>=10:keys.add(digest(b))
 # Additional TSV full path logs from prior actual tests, including non-PGN harnesses.
 prior_tsv_games=0;prior_tsv_plies=0
 for folder in ('day25-expansion','compute-coordinator-20261225','gen17-night','bt-feature-audit'):
  for p in sorted((root/folder).rglob('*games.tsv')):
   if own(p):continue
   stamp(p);mp=p.with_name(p.name.replace('games.tsv','moves.tsv'));stamp(mp);groups=collections.defaultdict(list)
   for z in csv.DictReader(mp.open(),delimiter='\t'):groups[int(z['pair']),int(z['candidate_color'])].append(z)
   for g in csv.DictReader(p.open(),delimiter='\t'):
    b=chess.Board();hist=g['opening'].split()
    for ply,u in enumerate(hist,1):
     b.push_uci(u)
     if ply>=10:keys.add(digest(b))
    l.need(b.fen(en_passant='fen')==g['opening_fen'],'prior TSV opening FEN mismatch');keys.add(digest(b));color={'white':0,'black':1}[g['candidate_color']];rr=groups.pop((int(g['pair']),color),[]);l.need(len(rr)==int(g['plies']),'prior TSV full path missing');prior_tsv_games+=1
    for ply,z in enumerate(rr):
     l.need(int(z['ply'])==ply and b.fen(en_passant='fen')==z['fen'],'prior TSV full board mismatch');b.push_uci(z['move']);keys.add(digest(b));prior_tsv_plies+=1
   l.need(not groups,'prior TSV orphan moves require separate provenance review')
  for p in sorted((root/folder).rglob('openings.tsv')):
   if own(p):continue
   stamp(p)
   for line in p.open():
    parts=line.rstrip('\n').split('\t');l.need(len(parts)in (2,3),'prior TSV opening schema');fen,ms=parts[-2:];b=chess.Board()
    for ply,u in enumerate(ms.split(),1):
     b.push_uci(u)
     if ply>=10:keys.add(digest(b))
    l.need(b.fen(en_passant='fen')==fen,'prior frozen TSV opening FEN');keys.add(digest(b))
 # Existing frozen test panels not necessarily played yet. Reject malformed or unknown histories, no silent ignore.
 for p in sorted((root/'day25-expansion').rglob('*openings*.jsonl')):
  if own(p):continue
  stamp(p)
  for q in l.readj(p):
   if 'moves_uci'in q:
    replay(q['moves_uci']);keys.update(q.get('suffix_keys',[]))
   else:l.need(False,'unknown prior opening panel schema '+str(p))
 l.need(all(isinstance(k,str)and len(k)==64 and all(t in '0123456789abcdef'for t in k)for k in keys),'canonical key format')
 return m,digest,lambda k:k in keys or base_known(k),dict(schema='E094_FULL_PATH_EXCLUSION_V1',r2_proof_sha256=freeze['expected_proof_sha256'],r2_receipt_sha256=l.sha(r2receipt),v3_source_receipt_sha256=l.sha(source_receipt),local_refs=refs,additional_keys=len(keys),additional_keys_sha256=l.h(l.canon(sorted(keys))),v3_full_source_games=games,v3_full_source_plies=plies,prior_pgn_games=prior_pgn_games,prior_pgn_plies=prior_pgn_plies,prior_tsv_games=prior_tsv_games,prior_tsv_plies=prior_tsv_plies,historical_unknowns=proof['missing'],global_historical_clearance=False)

def choose(candidates,scouts):
 l.need(len(candidates)==len(scouts)==len(PANELS)*CANDIDATES,'qualification complete count');out=[];counts=collections.Counter();reject=collections.Counter()
 for q,z in zip(candidates,scouts):
  l.need(z['id']==q['id'],'qualification ordering');panel=q['panel']
  if z['actual_nodes']!=SCOUT or z['depth']<2 or abs(z['score'])>100:reject[panel]+=1;continue
  if counts[panel]>=PAIRS:continue
  i=counts[panel];counts[panel]+=1;out.append(dict(q,pair=i,scout_cp=z['score'],scout_nodes=z['actual_nodes'],scout_depth=z['depth']))
 l.need(counts=={p:PAIRS for p in PANELS},'insufficient neutral starts: stop, no fallback');l.need(len({k for q in out for k in q['suffix_keys']})==3*len(out),'global panel suffix duplicate');return out,dict(rejected_nonexact_or_unbalanced=dict(reject),counts=dict(counts))

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('plan','freeze','verify','preflight'),default='preflight');p.add_argument('--dev-gate',type=Path);p.add_argument('--dev-gate-sha');p.add_argument('--matched-plan-sha');p.add_argument('--r2-review',type=Path);p.add_argument('--r2-receipt',type=Path);p.add_argument('--r2-proof',type=Path);p.add_argument('--source-receipt',type=Path);p.add_argument('--review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);out=root/'day25-expansion/E094-INDEPENDENT-PANELS'
 if a.mode=='preflight':print(json.dumps(l.preflight(root)));return
 l.need(a.mode in ('plan','verify')or bool(a.lease),'separate panel-only lease required');l.need(all((a.dev_gate,a.dev_gate_sha,a.matched_plan_sha,a.r2_review,a.r2_receipt,a.r2_proof,a.source_receipt)),'exact gate inputs required');check_dev(a.dev_gate,a.dev_gate_sha,a.matched_plan_sha)
 for name,d in l.PINS.items():l.need(l.sha(root/name)==d,'teacher pin mismatch')
 l.need(l.sha(root/'day25-expansion/fresh-pilot/screen')==SCREEN_BINARY_SHA and l.sha(root/'day25-expansion/fresh-pilot/screen.cpp')==SCREEN_SOURCE_SHA,'same vetted 20k paired harness exact pin')
 m,digest,known,proof=prior_exclusions(root,a.r2_review,a.r2_receipt,a.r2_proof,a.source_receipt)
 expected=dict(schema='AG05_AG07_E094_INDEPENDENT_PAIRED_PANEL_REVIEW_V1',run=RUN,driver_sha256=l.sha(Path(__file__)),actual_dev_gate_sha256=a.dev_gate_sha,matched_plan_sha256=a.matched_plan_sha,exclusion_proof_sha256=l.h(l.canon(proof)),panels=list(PANELS),pairs_each=PAIRS,seed_start=SEED,seed_end=SEED+len(PANELS)*CANDIDATES-1,scout_candidates_each=CANDIDATES,qualification_nodes=SCOUT,qualification_abs_cp_max=100,node_screen_nodes=MATCH_NODES,screen_binary_sha256=SCREEN_BINARY_SHA,screen_source_sha256=SCREEN_SOURCE_SHA,screen_threads=1,screen_hash_mb=64,screen_profile='MAX-A2 Gen13 Search options identical both arms: pawn/cont/capt hist1, badcapt2,IIR1,TTEval2,razor1,lmrAdapt1,lmrHist1,HistPrune1,FutLmr1,Singular1',long_time_claim=False,panel_generation_authorized=True,matches_authorized=False,training_authorized=False)
 if a.mode=='plan':print(json.dumps(dict(expected,panel_generation_authorized=False,exclusion_summary={k:v for k,v in proof.items()if k!='local_refs'}),sort_keys=True));return
 l.need(a.review is not None and json.loads(a.review.read_text())==expected,'separate exact independent panel review required');l.need(a.mode=='verify' or l.preflight(root)['ok'],'safe storage')
 fam=m.book(root);seen=set();candidates=[]
 for arm,panel in enumerate(PANELS):
  for i in range(CANDIDATES):
   seed=SEED+arm*CANDIDATES+i;op=m.opening(seed,fam[i%len(fam)],digest,known,seen,True);candidates.append(dict(op,id=seed,panel=panel,candidate_index=i))
 l.need(len(seen)==3*len(candidates),'global candidate suffix uniqueness')
 if a.mode=='freeze' and not out.exists():out.mkdir(mode=0o700)
 l.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no pending path')
 def immutable(name,buf):
  f=out/name;l.need(not f.is_symlink(),'symlink')
  if f.exists():l.need(f.read_bytes()==buf,'immutable mismatch '+name);return
  used=sum(q.stat().st_size for q in out.iterdir()if q.is_file());l.need(a.mode=='freeze'and used+len(buf)<=CAP and l.preflight(out,used,len(buf))['ok'],'cap/storage/write mode');tmp=out/('.pending-'+name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  l.need(tmp.read_bytes()==buf,'write readback');os.link(tmp,f);tmp.unlink();fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd)
 immutable('EXCLUSION-PROOF.json',l.canon(proof)+b'\n');immutable('CONTRACT.json',l.canon(dict(expected,review_sha256=l.sha(a.review),scope='fresh independent research fixed-node paired qualification only, no match launch, no final Elo claim',pair_policy='candidate alternates white/black in both games of each exact pair, no replacement of incomplete/capped/overlap pairs after play; preserve raw games, report all censored and sensitivity',max_plies=300,fixed_nodes_per_turn=MATCH_NODES,expected_games=512,hard_match_nodes=512*300*MATCH_NODES,production_approved=False,champion_approved=False))+b'\n');immutable('CANDIDATES.jsonl',l.jl(candidates))
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(SCOUT)];batch=64;scouts=[];nodes=0;missing=False;t=time.monotonic();expected_files={f'SCOUT-{b:06d}.json'for b in range(0,len(candidates),batch)};l.need(all(f.name in expected_files for f in out.glob('SCOUT-*.json')),'unexpected scout batch')
 import chess
 for b in range(0,len(candidates),batch):
  sub=candidates[b:b+batch];name=f'SCOUT-{b:06d}.json';f=out/name
  # Driver parses signed int32 IDs; use deterministic batch-independent ordinal, not >2^31 seed IDs.
  inp=''.join(str(i)+' '+' '.join(q['moves_uci'])+'\n'for i,q in enumerate(sub,b)).encode()
  if f.exists():
   l.need(not missing,'noncontiguous scout batch');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();l.need(rec['batch']==b and rec['cmd']==cmd and rec['input_sha256']==l.h(inp) and rec['raw_sha256']==l.h(raw) and rec['stderr_sha256']==l.h(err)and rec['exit']==0,'scout raw receipt mismatch')
  else:
   missing=True;l.need(a.mode=='freeze'and time.monotonic()-t<900,'qualification lease/time');s=subprocess.run(cmd,input=inp,capture_output=True,timeout=120,env={**os.environ,'OMP_NUM_THREADS':'1'});l.need(s.returncode==0 and len(s.stdout)<=2**20 and len(s.stderr)<=65536,'systemic scout failure');raw=s.stdout;err=s.stderr;rec=dict(batch=b,cmd=cmd,input_sha256=l.h(inp),raw_sha256=l.h(raw),stderr_sha256=l.h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),exit=s.returncode)
  actual=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));l.need(len(actual)==len(sub),'scout output count')
  for (i,q),z in zip(enumerate(sub,b),actual):
   n=int(z['actual_nodes']);d=int(z['depth']);cp=int(z['score']);l.need(int(z['position'])==i and 0<n<=SCOUT and d>=0 and int(z['search_ns'])>=0 and chess.Move.from_uci(z['bestmove'])in chess.Board(q['fen']).legal_moves,'scout telemetry/move');nodes+=n;scouts.append(dict(id=q['id'],actual_nodes=n,depth=d,score=cp,bestmove=z['bestmove']))
  immutable(name,l.canon(rec)+b'\n')
 l.need(nodes<=len(candidates)*SCOUT,'hard scout nodes');selected,stats=choose(candidates,scouts);immutable('SCOUT-RESULTS.jsonl',l.jl(scouts))
 files={}
 for panel in PANELS:
  rs=[q for q in selected if q['panel']==panel];l.need(len(rs)==PAIRS,'panel count');name=panel+'-openings.jsonl';immutable(name,l.jl(rs));files[panel]=l.sha(out/name);immutable(panel+'-openings.tsv',''.join(str(q['pair'])+'\t'+q['fen']+'\t'+' '.join(q['moves_uci'])+'\n'for q in rs).encode())
 report=dict(run=RUN,status='PANEL_REVIEW_PENDING',proof_sha256=l.h(l.canon(proof)),contract_sha256=l.sha(out/'CONTRACT.json'),actual_scout_nodes=nodes,actual_scout_attempts=len(candidates),pairs=PAIRS*len(PANELS),games=512,distinct_suffix_keys=3*len(selected),qualification=stats,opening_sha256=files,qualified_fixed_node_cap=MATCH_NODES,matches_authorized=False,training_authorized=False,production_approved=False,champion_approved=False);immutable('REPORT.json',l.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':main()
