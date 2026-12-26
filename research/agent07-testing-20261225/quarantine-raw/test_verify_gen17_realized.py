import pathlib,random,unittest
import verify_gen17_realized as q
class Tests(unittest.TestCase):
 def stats(self,accept,ss,played):
  return dict(nodes_sampled=40000*len(ss),nodes_fast=2500*played,searches_sampled=len(ss),searches_fast=played,seconds_sampled=.1,seconds_fast=.1,game_seconds=.2,nodes_are_real=True,nodes_scout=20000,scout_cp=0,scout_depth=2,scout_accepted=accept)
 def test_opening_only(self):
  i=244752080;job=q.opening(i);x=dict(engine='Blackthink synthetic',index=i,moves=job,over='opening_rejected',samples=[],stats=self.stats(False,[],0))
  z,rows,c=q.game(x,i,job,lambda:None);self.assertEqual(z['result'],'OPENING_ONLY');self.assertEqual(z['gameplay_plies'],0);self.assertEqual(rows,[])
  with self.assertRaises(ValueError):q.game(dict(x,stats=dict(x['stats'],nodes_fast=1)),i,job,lambda:None)
 def test_accepted_separate_teacher(self):
  i=244752080
  while True:
   job=q.opening(i);b=q.chess.Board()
   for u in job:b.push_uci(u)
   if not b.is_check() and q.result(b)=='*':break
   i+=1
  ms=list(job);ss=[];r=random.Random(44)
  while len(ms)<300 and q.result(b)=='*':
   legal=sorted(b.legal_moves,key=q.chess.Move.uci);m=r.choice(legal)
   if (len(ms)-len(job))%5==0:
    t=next((x for x in legal if x!=m),m)
    ss.append(dict(ply=len(ms),cp=0,mate=None,bestmove=t.uci(),actual_nodes=40000,depth=2))
   ms.append(m.uci());b.push(m)
  result=q.result(b);x=dict(engine='Blackthink synthetic',index=i,moves=ms,over='ply-limit'if result=='*'else'stalemate',samples=ss,stats=self.stats(True,ss,len(ms)-len(job)))
  z,rows,c=q.game(x,i,job,lambda:None);self.assertGreater(z['gameplay_plies'],0);self.assertGreater(z['teacher_game_move_disagreements'],0);self.assertEqual((z['result'],z['ordered_25B_paths_sha256'],z['post_ply9_paths']),q.replay(ms,len(job),lambda:None))
  with self.assertRaises(ValueError):q.game(dict(x,stats=dict(x['stats'],scout_cp=101)),i,job,lambda:None)
 def test_worker_partition(self):
  lo=244752080;jobs=[(i,q.opening(i))for i in range(lo,lo+120)]
  self.assertEqual(len({i for w in range(6)for i in q.worker_order(jobs,lo,w,6)}),120)
  self.assertEqual(sum(len(q.worker_order(jobs,lo,w,6))for w in range(6)),120)
 def test_plan_metadata(self):
  p=pathlib.Path('day25-expansion/agent04-gen17-realized-proof/GEN17-REALIZED-FIRST4-PLAN.json');c=pathlib.Path('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json');b=p.read_bytes();a=c.read_bytes();self.assertEqual(q.sha(b),q.PLAN);self.assertEqual(q.sha(a),q.CLASS)
  todo,_=q.plancheck(q.e.decode(b),q.e.decode(a));self.assertEqual(len(todo),4)
  with self.assertRaises(ValueError):q.plancheck(dict(q.e.decode(b),raw_body_reads=1),q.e.decode(a))
if __name__=='__main__':unittest.main()
