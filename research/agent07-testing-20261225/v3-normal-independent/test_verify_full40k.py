import sys,unittest,chess,pathlib
import verify_full40k as v
sys.path.insert(0,str(pathlib.Path.cwd()/'day25-expansion/agent05-v3'));import full40k_v3 as p
class T(unittest.TestCase):
 def test_matched_plan(self):
  q=dict(full={'ordered_ids':list(range(11520))},common_dev={'ordered_ids':list(range(12000,14893))},full_epochs=8,seeds=[79,83]);good=set(range(11520))|set(range(12000,14893));self.assertEqual(v.matched_plan(q,good),p.matched_plan(q,good));good.remove(10);r=v.matched_plan(q,good);self.assertEqual(r,p.matched_plan(q,good));self.assertEqual(r['train_count'],11392);self.assertFalse(r['original_order_and_membership_unchanged'])
 def test_raw(self):
  board=chess.Board();board.push_uci('e2e4');q={'id':'x','history_moves':['e2e4'],'true_fen':board.fen(en_passant='fen')};raw=lambda n,m,cp:('position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n0\t'+str(n)+'\t4\t'+m+'\t'+str(cp)+'\t123\n').encode();self.assertEqual(v.labels_raw(raw(40000,'e7e5',-11),[(0,q)])[0]['status'],'accepted');self.assertEqual(v.labels_raw(raw(39999,'e7e5',5),[(0,q)])[0]['status'],'nonexact_or_depth');self.assertEqual(v.labels_raw(raw(40000,'e7e5',31900),[(0,q)])[0]['status'],'mate');
  with self.assertRaises((ValueError,chess.IllegalMoveError)):v.labels_raw(raw(40000,'e2e4',0),[(0,q)])
 def test_record_score_only(self):
  b=chess.Board();a=v.record(b,10,2600450000);z=v.record(b,-20,2600450000);self.assertEqual(a[:24],z[:24]);self.assertEqual(a[26:],z[26:]);self.assertNotEqual(a[24:26],z[24:26]);self.assertEqual(v.unpack(z)[1],-20)
if __name__=='__main__':unittest.main()
