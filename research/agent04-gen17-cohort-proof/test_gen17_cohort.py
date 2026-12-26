import collections,copy,pathlib,random,unittest
import gen17_cohort as p
h=p.h;v=p.v
class Test(unittest.TestCase):
 def fixture(self):
  base='synthetic/shard';lo=244501480;N=4;W=2;jobs=[];games=[];zs=[];cand=[];counts=collections.Counter();doc={}
  for seed in range(lo,lo+N):
   job=v.opening(seed);jobs.append([seed,job]);b=p.chess.Board();ms=list(job)
   for u in job:b.push_uci(u)
   # Construct a tiny reversible four-ply cycle from the synthetic seeded opening,
   # so claim-draw terminal and retained/excluded bookkeeping are actually exercised.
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
   self.assertTrue(cycle);samples=[];nfast=nsamp=0
   while len(ms)<300 and not b.is_game_over(claim_draw=True):
    i=len(ms);m=cycle[(i-12)%4];self.assertIn(m,b.legal_moves);u=m.uci()
    if (i-12)%5==0:samples.append(dict(ply=i,cp=10,mate=None,bestmove=u,actual_nodes=20000,depth=3));nsamp+=1
    else:nfast+=1
    ms.append(u);b.push(m)
   result=b.result(claim_draw=True);over='ply-limit'if result=='*'else 'checkmate'if b.is_checkmate()else 'threefold'
   g=dict(engine='Blackthink synthetic',index=seed,moves=ms,samples=samples,over=over,stats=dict(nodes_sampled=nsamp*20000,nodes_fast=nfast*2500,searches_sampled=nsamp,searches_fast=nfast,seconds_sampled=0.1,seconds_fast=0.1,game_seconds=0.2,nodes_are_real=True))
   z,c,co=v.verify_game(g,seed,job,lambda:None);games.append(g);zs.append(z);cand+=c;counts.update(co)
  retained=[];excluded=[];seen=set()
  for x in cand:
   k=x['network_symmetry_sha256']
   if k in seen:excluded.append(dict(game_id=x['game_id'],ply=x['ply'],network_symmetry_sha256=k,reason='canonical_duplicate_prior_or_current'));counts['excluded_canonical_duplicate_prior_or_current']+=1
   else:retained.append(x);seen.add(k)
  complete=[dict(seed=g['index'],result=z['result'],moves=g['moves'],termination=g['over'])for g,z in zip(games,zs)if z['result']!='*'];doc['jobs.json']=p.canon(jobs);doc['games-complete.jsonl']=b''.join(p.canon(x)for x in complete);doc['retained.jsonl']=b''.join(p.canon(x)for x in retained);doc['excluded.jsonl']=b''.join(p.canon(x)for x in excluded)
  for w in range(W):doc[f'worker{w}.jsonl']=b''.join(p.canon(g)for g in games[w::W])
  # At least one retained and one complete in this deterministic synthetic fixture.
  self.assertTrue(retained and complete)
  for n,b in doc.items():
   if not b:doc[n]=b'\n' # actual test fixture ensures nonempty exclusions via an explicit historical exclusion
  if not excluded:
   x=retained.pop();excluded=[dict(game_id=x['game_id'],ply=x['ply'],network_symmetry_sha256=x['network_symmetry_sha256'],reason='historical_AB')];counts['excluded_historical_AB']+=1;doc['retained.jsonl']=b''.join(p.canon(z)for z in retained);doc['excluded.jsonl']=p.canon(excluded[0])
  rr={base+'/'+n:dict(path=base+'/'+n,sha256=p.sha(b),bytes=len(b))for n,b in doc.items()};x=dict(directory=base,seed_start=lo,attempts=N,workers=W,complete=len(complete),retained=len(retained),expected_excluded=len(excluded),report_ref={'sha256':'a'*64},container_sha256='b'*64,container_paths=['synthetic/archive.zip'],file_refs_sha256=p.sha(p.canon(list(rr.values()))));report=dict(counts=dict(counts),eligible_local_candidates=len(retained),all_actual_nodes=sum(z['nodes_sampled']+z['nodes_fast']for z in zs),sample_nodes_terminal_games=sum(z['nodes_sampled']for z in zs if z['result']!='*'))
  for k,fun in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:report[k]=dict(collections.Counter(fun(z)for z in retained))
  class F:
   def read(self,name,digest,size):b=doc[name.removeprefix(base+'/')];p.need(p.sha(b)==digest and len(b)==size,'fixture byte pin');return b
  return F(),x,rr,report,doc,zs
 def test_compact_full_shard(self):
  f,x,rr,r,doc,zs=self.fixture();z=p.prove_shard(f,x,rr,r,lambda:None);self.assertEqual(z['actual_worker_games_replayed'],4);self.assertEqual(z['raw_game_ledger_sha256'],p.sha(p.canon(zs)));self.assertEqual(len(z['worker_ledgers']),2);self.assertEqual(z['worker_ledgers'][0]['ordered_game_ledger_sha256'],p.sha(p.canon(zs[::2])));self.assertNotIn('raw_game_ledger',z)
 def test_worker_order_and_file_digest(self):
  f,x,rr,r,doc,_=self.fixture();name='worker0.jsonl';doc[name]=b'\n'.join(reversed(doc[name].splitlines()))+b'\n';rr[x['directory']+'/'+name].update(sha256=p.sha(doc[name]),bytes=len(doc[name]))
  with self.assertRaises(ValueError):p.prove_shard(f,x,rr,r,lambda:None)
 def test_report_and_complete_mismatch(self):
  f,x,rr,r,doc,_=self.fixture();r['all_actual_nodes']+=1
  with self.assertRaises(ValueError):p.prove_shard(f,x,rr,r,lambda:None)
 def test_exact_frozen_plan(self):
  root=pathlib.Path.cwd();plan=p.parse((root/p.PLAN_REL).read_bytes());todo,desc=p.plan_validate(plan);self.assertEqual(len(todo),2)
  q=copy.deepcopy(plan);q['selected_shards'].pop();q['selected_shards_sha256']=p.sha(p.canon(q['selected_shards']))
  with self.assertRaises(ValueError):p.plan_validate(q)
if __name__=='__main__':unittest.main(verbosity=2)
