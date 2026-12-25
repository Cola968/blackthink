import collections as C,importlib.util,json,pathlib,random,tempfile,unittest,copy
from unittest.mock import patch
import chess
import verify_special as v

class SpecialTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  p=pathlib.Path('day25-expansion/agent05-v3/source_v3_parallel.py')
  spec=importlib.util.spec_from_file_location('producer_test_only',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);cls.base=m.load(pathlib.Path.cwd());m.configure(cls.base,'special');cls.base.TRAIN=80;cls.base.DEV=40
 def test_state_replay_parity(self):
  import sys
  sys.path.insert(0,str(pathlib.Path.cwd()/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
  rng=random.Random(141);b=chess.Board()
  for _ in range(120):
   self.assertEqual(v.key(b),digest(b));self.assertEqual(v.state(b,v.key(b)),self.base.state(b,digest))
   if b.is_game_over():b=chess.Board()
   b.push(rng.choice(list(b.legal_moves)))
 def test_rare_selection_supply_parity(self):
  '''Rare scarcity, cross-split canonical ownership, row quotas, games, spacing.'''
  seeds={sp:iter([i for i in range(v.SEED,v.SEED+10000)if v.split(i)==sp])for sp in v.GOAL};pool=[];n=0
  for sp in v.GOAL:
   for ph in v.PHASES:
    for stm in v.COLORS:
     for _ in range(60):
      i=next(seeds[sp]);n+=1
      # Varied overlapping rarities; forcing required on half, ep intentionally scarce.
      flags={k:n%(j+2)==0 for j,k in enumerate(v.MIN)}
      flags['legal_ep']=n%71==0
      pool.append(dict(id=str(n),canonical_sha256=str(n),index=i,ply=24,split=sp,phase=ph,stm=stm,**flags,fen='',history_sha256='',game_sha256=''))
  # Cross-split canonical duplicate and same-game close spacing.
  pool[-1]['canonical_sha256']=pool[0]['canonical_sha256']
  pool[1]['index']=pool[0]['index'];pool[1]['ply']=25
  by=C.defaultdict(list)
  for z in pool:by[z['split'],z['phase'],z['stm']].append(z)
  owned,supply=self.base.source_supply(by);rows,cells,details=self.base.select(owned)
  self.assertEqual(v.summarize_select(pool,{'train':80,'validation':40}),(rows,supply,cells,details));self.assertEqual(len(rows),120)
  self.assertTrue(all(0<details[sp]['targeted']<=n//4 for sp,n in [('train',80),('validation',40)]))
  self.assertEqual(len({r['canonical_sha256']for r in rows}),120)
 def test_rare_shortfall_unchanged(self):
  # No rare flags: quota shortage should remain exposed, not silently fallback.
  n=0;pool=[];seeds={sp:iter([i for i in range(v.SEED,v.SEED+10000)if v.split(i)==sp])for sp in v.GOAL}
  for sp in v.GOAL:
   for ph in v.PHASES:
    for stm in v.COLORS:
     for _ in range(30):
      n+=1;pool.append(dict(id=str(n),canonical_sha256=str(n),index=next(seeds[sp]),ply=24,split=sp,phase=ph,stm=stm,**{k:False for k in v.MIN},fen='',history_sha256='',game_sha256=''))
  by=C.defaultdict(list)
  for z in pool:by[z['split'],z['phase'],z['stm']].append(z)
  owned,supply=self.base.source_supply(by);rows,cells,details=self.base.select(owned)
  self.assertEqual(v.summarize_select(pool,{'train':80,'validation':40}),(rows,supply,cells,details));self.assertEqual(len(rows),120)
  self.assertTrue(all(details[sp]['targeted']==0 and len(details[sp]['quota_shortfalls'])==len(v.MIN)for sp in details))
  self.assertEqual(self.base.quality(rows)['status'],'SOURCE_GATE_BLOCK')
 def test_duplicate_candidate_block(self):
  z=dict(id='x',canonical_sha256='a',index=v.SEED,split=v.split(v.SEED),phase='opening',stm='white',ply=20,**{k:False for k in v.MIN})
  with self.assertRaises(ValueError):v.summarize_select([z,z],{'train':8,'validation':8})
 def raw_fixture(self):
  chunk=[{'index':11,'moves_uci':['e2e4']},{'index':12,'moves_uci':['d2d4']}];raw=v.jl([{'index':x['index']}for x in chunk]);inp=b'11 e2e4\n12 d2d4\n';cmd=['pinned']
  a=dict(batch=0,cmd=cmd,exit=0,input_sha256=v.h(inp),raw_stdout_sha256=v.h(raw),stderr_sha256=v.h(b''),stdout_utf8=raw.decode(),stderr_utf8='',source_binary_sha256=v.BINARY)
  return a,chunk,cmd
 def test_raw_valid(self):
  a,j,c=self.raw_fixture();self.assertEqual([x['index']for x in v.decode_raw_batch(a,0,j,c)],[11,12])
 def test_raw_partial_and_malformed_reject(self):
  a,j,c=self.raw_fixture()
  for raw in [v.jl([{'index':11}]),v.jl([{'index':11},{'index':11}]),v.jl([{'index':12},{'index':11}]),b'{not json\n']:
   b=copy.deepcopy(a);b['stdout_utf8']=raw.decode();b['raw_stdout_sha256']=v.h(raw)
   with self.assertRaises((ValueError,TypeError)):v.decode_raw_batch(b,0,j,c)
  for key,val in [('exit',1),('source_binary_sha256','bad'),('raw_stdout_sha256','bad'),('input_sha256','bad'),('cmd',['wrong'])]:
   b=copy.deepcopy(a);b[key]=val
   with self.assertRaises(ValueError):v.decode_raw_batch(b,0,j,c)
 def test_terminal_artifact_set(self):
  with tempfile.TemporaryDirectory()as d:
   o=pathlib.Path(d);meta=['CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json','PRESELECTION-SUPPLY.json']
   for n in meta:(o/n).write_text('x')
   (o/'RAW-000000.json').write_text('x')
   self.assertEqual(len(v.terminal_files(o,2)),7)
   (o/'.pending-RAW-000032.json').write_text('partial')
   with self.assertRaises(ValueError):v.terminal_files(o,2)
   (o/'.pending-RAW-000032.json').unlink();(o/'RAW-000000.json').unlink()
   with self.assertRaises(ValueError):v.terminal_files(o,2)
 def test_normal_whole_path_replay(self):
  # Small mock receipt; includes rejected and censored games, not just selected rows.
  # The real 563-batch receipt is independently pinned at runtime, never here.
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);normal=root/'day25-expansion/agent05-v3-normal';source=root/'day25-expansion/agent05-v3';normal.mkdir(parents=True);source.mkdir()
   moves='e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 e1g1 e8g8 c2c3 d7d6'.split();moves2=moves+'b1d2 c8e6 f1e1 a7a6'.split()
   board,keys=v.legal_path(moves)
   hold=[dict(arm=arm,index=i,moves_uci=moves,suffix_keys=keys,opening_key=keys[-1],fen=board.fen(en_passant='fen'))for arm,n in [('node',128),('time',256)]for i in range(n)]
   jobs=[dict(index=v.NORMAL_SEED+i,moves_uci=moves)for i in range(2)]
   raw=v.jl([dict(index=jobs[0]['index'],moves=moves,over='opening_rejected'),dict(index=jobs[1]['index'],moves=moves2,over='ply-limit')])
   inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs).encode();cmd=['pinned']
   a=dict(batch=0,cmd=cmd,exit=0,input_sha256=v.h(inp),raw_stdout_sha256=v.h(raw),stderr_sha256=v.h(b''),stdout_utf8=raw.decode(),stderr_utf8='',source_binary_sha256=v.BINARY)
   for n in ['CONTRACT.json','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json','PRESELECTION-SUPPLY.json']:(normal/n).write_text('mock')
   (normal/'JOBS.jsonl').write_bytes(v.jl(jobs));(normal/'HOLDOUT.jsonl').write_bytes(v.jl(hold));(normal/'RAW-000000.json').write_bytes(v.canon(a)+b'\n')
   before=v.terminal_files(normal,2);refs={k:x for k,x in before.items()if k!='PRESELECTION-SUPPLY.json'}
   rp=source/'AG07-NORMAL-SOURCE-RECEIPT.json';r=dict(independent_replay=True,source_run=v.NORMAL_RUN,status='SOURCE_GATE_REVIEW_PENDING',training_authorized=False,labels_authorized=False,source_artifact_hashes=refs,supply_sha256=before['PRESELECTION-SUPPLY.json'],independent_legal_plies=len(moves)+len(moves2));rp.write_bytes(v.canon(r)+b'\n')
   with patch.object(v,'NORMAL_ATTEMPTS',2),patch.object(v,'NORMAL_RECEIPT',v.sha(rp)):
    got,allkeys,count,plies=v.normal_exclusion(root,cmd)
    self.assertEqual(got,refs);self.assertEqual(allkeys,set(v.legal_path(moves2)[1]));self.assertEqual(count,2);self.assertEqual(plies,28)
    (normal/'RAW-000000.json').write_bytes(v.canon(a)+b'\n ')
    with self.assertRaises(ValueError):v.normal_exclusion(root,cmd)
if __name__=='__main__':unittest.main()
