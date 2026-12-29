import unittest, chess
from targeted import start, CLASSES, OWNER, GATE
from verify_targeted import material,M
from verify_night_selfplay import orbit
from produce_night_selfplay import telemetry
class CompositionTests(unittest.TestCase):
 def test_material_legal_and_quiet(self):
  for i in range(len(CLASSES)):
   for seed in range(25):
    n,b=start(seed,i)
    self.assertTrue(b.is_valid()); self.assertFalse(b.is_check()); self.assertEqual(M[n],material(b));self.assertEqual(0,b.halfmove_clock);self.assertEqual(1,b.fullmove_number);self.assertFalse(any(b.is_capture(m) or m.promotion for m in b.legal_moves))
    if n=='KBB-K':
     bs=list(b.pieces(chess.BISHOP,True)|b.pieces(chess.BISHOP,False));self.assertEqual(2,len(set(bool(chess.BB_SQUARES[sq]&chess.BB_LIGHT_SQUARES) for sq in bs)))
 def test_determinism(self):
  for i in range(len(CLASSES)):
   self.assertEqual(start(12,i)[1].fen(),start(12,i)[1].fen())
 def test_symmetry_key(self):
  for i in range(len(CLASSES)):
   b=start(13,i)[1];self.assertEqual(orbit(b),orbit(b.mirror())); self.assertEqual(orbit(b),orbit(b.transform(chess.flip_horizontal)))
 def test_telemetry_reject_fallback(self):
  m=chess.Move.from_uci('e2e4');s='ram72 nodes 10000 score 12 depth 8 completed e2e4 played e2e4 hidden 512'
  with self.assertRaises(ValueError):telemetry({'string':s},m,10000)
 def test_telemetry_abort(self):
  m=chess.Move.from_uci('e2e4');s='ram72 nodes 10000 score 12 depth 8 completed e2e3 played e2e4 hidden 768';self.assertFalse(telemetry({'string':s},m,10000)[-1])
 def test_telemetry_bad_nodes(self):
  m=chess.Move.from_uci('e2e4');s='ram72 nodes 13000 score 12 depth 8 completed e2e4 played e2e4 hidden 768'
  with self.assertRaises(ValueError): telemetry({'string':s},m,10000)
if __name__=='__main__':unittest.main()
