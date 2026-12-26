import collections,copy,pathlib,unittest
import gen17_realized as p
h=p.h
class Test(unittest.TestCase):
 def fixture_game(self,seed,accept):
  job=p.opening(seed);b=p.chess.Board();ms=list(job)
  for u in job:b.push_uci(u)
  n=len(job);samples=[];nfast=nsamp=0
  if accept:
   cycle=None;initial=b.fen().split()[:4]
   for m1 in list(b.legal_moves):
    if b.piece_type_at(m1.from_square)!=p.chess.KNIGHT or b.is_capture(m1):continue
    b.push(m1)
    for m2 in list(b.legal_moves):
     if b.piece_type_at(m2.from_square)!=p.chess.KNIGHT or b.is_capture(m2):continue
     b.push(m2);a=p.chess.Move(m1.to_square,m1.from_square);z=p.chess.Move(m2.to_square,m2.from_square)
     if a in b.legal_moves:
      b.push(a)
      if z in b.legal_moves:
       b.push(z)
       if b.fen().split()[:4]==initial:cycle=[m1,m2,a,z]
       b.pop()
      b.pop()
     b.pop()
     if cycle:break
    b.pop()
    if cycle:break
   self.assertTrue(cycle)
   while len(ms)<300 and p.realized_result(b)=='*':
    i=len(ms);m=cycle[(i-n)%4];u=m.uci();self.assertIn(m,b.legal_moves)
    if (i-n)%5==0:
     teacher=next((x for x in b.legal_moves if x!=m),m);samples.append(dict(ply=i,cp=10,mate=None,bestmove=teacher.uci(),actual_nodes=40000,depth=3));nsamp+=1
    nfast+=1;ms.append(u);b.push(m)
  over='threefold'if accept else'opening_rejected';g=dict(engine='Blackthink synthetic',index=seed,moves=ms,samples=samples,over=over,stats=dict(nodes_scout=20000,scout_cp=0 if accept else 180,scout_depth=4,scout_accepted=accept,nodes_sampled=nsamp*40000,nodes_fast=nfast*2500,searches_sampled=nsamp,searches_fast=nfast,seconds_sampled=0.1,seconds_fast=0.1,game_seconds=0.2,nodes_are_real=True))
  return job,g
 def test_rejected_opening_only_and_accepted_teacher_diff(self):
  seed=244752080;j,g=self.fixture_game(seed,False);z,c,cc=p.verify_game(g,seed,j,lambda:None);self.assertEqual((z['result'],z['gameplay_plies'],len(c)),('OPENING_ONLY',0,0));self.assertEqual(dict(cc),{'opening_rejected':1});j,g=self.fixture_game(seed,True);z,c,cc=p.verify_game(g,seed,j,lambda:None);self.assertTrue(z['scout_accepted']);self.assertGreater(z['teacher_game_move_disagreements'],0);self.assertEqual(z['result'],'1/2-1/2');self.assertEqual(z['gameplay_plies'],len(g['moves'])-len(j));self.assertTrue(c)
 def test_no_prospective_draw_claim(self):
  b=p.chess.Board();u=['g1f3','g8f6','f3g1','f6g8']*2
  for m in u[:7]:b.push_uci(m)
  self.assertTrue(b.can_claim_threefold_repetition());self.assertEqual(p.realized_result(b),'*');b.push_uci(u[7]);self.assertEqual(p.realized_result(b),'1/2-1/2')
 def test_invalid_scout_and_sample(self):
  seed=244752080;j,g=self.fixture_game(seed,True)
  for mut in (lambda x:x['stats'].__setitem__('scout_accepted',False),lambda x:x['stats'].__setitem__('scout_cp',101),lambda x:x['samples'][0].__setitem__('bestmove','a1a8'),lambda x:x['samples'].pop(),lambda x:x['stats'].__setitem__('nodes_fast',-1)):
   bad=copy.deepcopy(g);mut(bad)
   with self.assertRaises((ValueError,p.chess.IllegalMoveError)):p.verify_game(bad,seed,j,lambda:None)
  j,g=self.fixture_game(seed,False);g['moves'].append('a2a3')
  with self.assertRaises(ValueError):p.verify_game(g,seed,j,lambda:None)
 def test_full_mixed_shard_compact(self):
  base='synthetic/shard';lo=244752082;N=4;W=2;jobs=[];games={};led={};cand=[];counts=collections.Counter();docs={}
  for seed in range(lo,lo+N):
   j,g=self.fixture_game(seed,seed%2==0);z,c,cc=p.verify_game(g,seed,j,lambda:None);jobs.append([seed,j]);games[seed]=g;led[seed]=z;cand+=c;counts.update(cc)
  retained=[];excluded=[];seen=set()
  for z in cand:
   k=z['network_symmetry_sha256']
   if k in seen:excluded.append(dict(game_id=z['game_id'],ply=z['ply'],network_symmetry_sha256=k,reason='canonical_duplicate_prior_or_current'));counts['excluded_canonical_duplicate_prior_or_current']+=1
   else:retained.append(z);seen.add(k)
  if not excluded:
   z=retained.pop();excluded.append(dict(game_id=z['game_id'],ply=z['ply'],network_symmetry_sha256=z['network_symmetry_sha256'],reason='claude_frozen_union'));counts['excluded_claude_frozen_union']+=1
  complete=[dict(seed=i,result=led[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if led[i]['scout_accepted']and led[i]['result']!='*'];docs['jobs.json']=p.canon(jobs);docs['games-complete.jsonl']=b''.join(p.canon(x)for x in complete);docs['retained.jsonl']=b''.join(p.canon(x)for x in retained);docs['excluded.jsonl']=b''.join(p.canon(x)for x in excluded)
  for w in range(W):docs[f'worker{w}.jsonl']=b''.join(p.canon(games[i])for i in p.worker_order(jobs,lo,w,W))
  rr={base+'/'+n:dict(path=base+'/'+n,sha256=p.sha(b),bytes=len(b))for n,b in docs.items()};x=dict(directory=base,seed_start=lo,attempts=N,workers=W,complete=len(complete),accepted=2,opening_rejected=2,unresolved=0,terminal_sample_rows=counts['sampled_terminal_games'],retained=len(retained),expected_excluded=len(excluded),report_ref={'sha256':'a'*64},container_sha256='b'*64,container_paths=['synthetic/archive.zip'],file_refs_sha256=p.sha(p.canon(list(rr.values()))));t=sum(z['nodes_sampled']for z in led.values());g=sum(z['nodes_fast']for z in led.values());s=sum(z['nodes_scout']for z in led.values());report=dict(counts=dict(counts),eligible_local_candidates=len(retained),all_teacher_actual_nodes=t,all_game_actual_nodes=g,all_scout_actual_nodes=s,all_actual_nodes=t+g+s,sample_nodes_terminal_games=t)
  for k,fun in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:report[k]=dict(collections.Counter(fun(z)for z in retained))
  class F:
   def read(self,name,digest,size):b=docs[name.removeprefix(base+'/')];p.need(p.sha(b)==digest and len(b)==size,'fixture byte pin');return b
  z=p.prove_shard(F(),x,rr,report,lambda:None);self.assertEqual((z['actual_worker_attempts_replayed'],z['actual_gameplay_accepted'],z['actual_opening_only_rejected']),(4,2,2));self.assertEqual(z['raw_game_ledger_sha256'],p.sha(p.canon([led[i]for i in sorted(led)])));self.assertNotIn('raw_game_ledger',z)
  report['all_scout_actual_nodes']+=1
  with self.assertRaises(ValueError):p.prove_shard(F(),x,rr,report,lambda:None)
 def test_frozen_plan(self):
  root=pathlib.Path.cwd();pl=p.parse((root/p.PLAN_REL).read_bytes());cl=p.parse((root/p.CLASS_REL).read_bytes());todo,desc=p.plan_validate(pl,cl);self.assertEqual(len(todo),4);bad=copy.deepcopy(pl);bad['selected_shards'].pop();bad['selected_shards_sha256']=p.sha(p.canon(bad['selected_shards']))
  with self.assertRaises(ValueError):p.plan_validate(bad,cl)
if __name__=='__main__':unittest.main(verbosity=2)
