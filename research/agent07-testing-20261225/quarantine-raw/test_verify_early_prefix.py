import random,unittest,hashlib,copy
import chess
import verify_early_prefix as q
class Tests(unittest.TestCase):
 def test_synthetic_game(self):
  cfg=dict(seed=123,random_plies=10,max_plies=12,sample_every=2);b=chess.Board();rng=random.Random(int(q.sha(b'123:game:7')[:16],16));ms=[];samples=[]
  for j in range(12):
   m=rng.choice(sorted(b.legal_moves,key=chess.Move.uci))
   if j>=10 and j%2==0:
    fen=b.fen();samples.append(dict(ply=j,fen=fen,position_id=q.sha(' '.join(fen.split()[:5]).encode()),score_cp=0,mate=None,bestmove=m.uci()))
   ms.append(m.uci());b.push(m)
  g=dict(schema=1,index=7,engine_name='Blackthink synthetic',config_sha256=q.sha(q.canon(cfg)),moves=ms,samples=samples,result='*',termination='PLY_LIMIT')
  out=q.game(g,cfg,7,{},lambda:None);self.assertEqual(out['plies'],12);self.assertEqual(out['post_ply9_paths'],3)
  for bad in (dict(g,index=8),dict(g,moves=ms[:-1]),dict(g,termination='wrong'),dict(g,samples=[dict(samples[0],fen='bad')])):
   with self.assertRaises((ValueError,KeyError)):q.game(bad,cfg,7,{},lambda:None)
 def test_25b(self):
  import struct
  def key(b):
   nib=bytearray(16)
   for i,(_,p)in enumerate(sorted(b.piece_map().items())):nib[i//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(i%2))
   return struct.pack('<Q',int(b.occupied))+bytes(nib)+bytes([not b.turn])
  b=chess.Board();r=random.Random(44)
  for j in range(64):
   self.assertEqual(q.canonical25(b),min(key(b),key(b.mirror()),key(b.transform(chess.flip_horizontal)),key(b.mirror().transform(chess.flip_horizontal))))
   if not list(b.legal_moves):break
   b.push(r.choice(list(b.legal_moves)))
 def test_labels(self):
  x={'fen':chess.Board().fen(),'score_cp':3,'bestmove':'e2e4'};header=b'position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n'
  batches=[header+b'0\t40000\t2\td2d4\t5\t0\n']+[header]*5
  y=dict(x,source_score_cp=3,source_bestmove='e2e4',score_cp=5,bestmove='d2d4',teacher_actual_nodes=40000,teacher_depth=2,teacher_requested_nodes=40000)
  self.assertEqual(q.labels(batches,[x],[y],lambda:None),({},40000))
  with self.assertRaises(ValueError):q.labels(batches,[x],[dict(y,score_cp=0)],lambda:None)
 def test_duplicate(self):
  with self.assertRaises(ValueError):q.decode(b'{"x":1,"x":2}')
if __name__=='__main__':unittest.main()
