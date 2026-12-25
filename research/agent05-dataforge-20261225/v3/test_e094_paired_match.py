import sys,unittest,copy,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import e094_paired_match as e;import chess
class T(unittest.TestCase):
 def fixture(self):
  b=chess.Board();hist=['f2f3','e7e5']
  for u in hist:b.push_uci(u)
  opening=dict(fen=b.fen(en_passant='fen'),moves_uci=hist)
  rows=[]
  for i,u in enumerate(['g2g4','d8h4']):
   rows.append(dict(pair='0',candidate_color='0',ply=str(i),fen=b.fen(en_passant='fen'),move=u,candidate=str(int(b.turn)),nodes='20',depth='2'));b.push_uci(u)
  g=dict(pair='0',candidate_color='white',opening=' '.join(hist),opening_fen=opening['fen'],plies='2',control_nodes='20',candidate_nodes='20',max_node_overrun='0',termination='mate',result_candidate='0');return g,rows,opening
 def test_actual_legal_replay(self):
  g,r,o=self.fixture();z=e.validate_game(g,r,o,lambda b:hashlib.sha256(b.fen().encode()).hexdigest(),lambda k:False);self.assertEqual(z['score'],0);self.assertEqual(z['nodes'],[20,20]);self.assertEqual(z['plies'],2)
 def test_node_mismatch_reject(self):
  g,r,o=self.fixture();g['candidate_nodes']='21'
  with self.assertRaises(ValueError):e.validate_game(g,r,o,lambda b:b.fen(),lambda k:False)
 def test_bootstrap_conservative_caps(self):
  rows=[dict(pair=i,score=s)for i in range(64)for s in(1,None)];r=e.summarize(rows,list(range(64)));self.assertEqual(r['score_lower'],.5);self.assertEqual(r['score_upper'],1);self.assertFalse(r['gate']);self.assertEqual(r['caps'],64)
 def test_small_strict_not_proof(self):
  rows=[dict(pair=i,score=1)for i in range(31)for _ in range(2)];self.assertFalse(e.summarize(rows,list(range(31)))['gate'])
if __name__=='__main__':unittest.main()
