import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_human_pack_review import reconcile_records
from n6_training_reference import pack_fen

class ReviewRows(unittest.TestCase):
    def fixture(self, path):
        rows=[{'id':0,'game_index':0,'fen':'4k3/8/8/8/8/8/4P3/4K3 w - - 0 1','wdl':2,'split':'train'},
              {'id':1,'game_index':1,'fen':'4k3/8/8/8/8/8/3P4/4K3 w - - 0 1','wdl':0,'split':'validation'},
              {'id':2,'game_index':0,'fen':'4k3/8/8/8/8/8/2P5/4K3 w - - 0 1','wdl':2,'split':'train'}]
        labels=[{'id':i,'game_index':r['game_index'],'disposition':'accepted','label':{'score_cp':50-i,'best':'e1f1','depth':7,'nodes':40000}} for i,r in enumerate(rows[:2])]
        labels.append({'id':2,'game_index':0,'disposition':'mate','label':None})
        files=[]
        for r,l in zip(rows[:2],labels[:2]):
            name=r['split']+'-00000.btd'
            (path/name).write_bytes(pack_fen(r['fen'],l['label']['score_cp'],r['wdl'],r['game_index']))
            files.append({'file':name,'split':r['split'],'rows':1})
        counts={'train':1,'validation':1}
        return rows,labels,{'rows':counts,'files':files},{'rows':counts,'label_filters':{'accepted':2,'mate':1}}

    def test_exact_record_reconciliation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); args=self.fixture(p)
            acc,count,filters=reconcile_records(p,*args)
            self.assertEqual(len(acc),2); self.assertEqual(count,{'train':1,'validation':1})
            self.assertEqual(filters,{'accepted':2,'mate':1})

    def test_wrong_score_bytes_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rows,labels,m,q=self.fixture(p)
            (p/'train-00000.btd').write_bytes(pack_fen(rows[0]['fen'],51,2,0))
            with self.assertRaisesRegex(ValueError,'BTDATA byte mismatch'):
                reconcile_records(p,rows,labels,m,q)

    def test_reordered_or_missing_labels_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rows,labels,m,q=self.fixture(p)
            with self.assertRaisesRegex(ValueError,'label identity mismatch'):
                reconcile_records(p,rows,list(reversed(labels)),m,q)
            with self.assertRaisesRegex(ValueError,'count mismatch'):
                reconcile_records(p,rows,labels[:-1],m,q)

    def test_trailing_record_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); args=self.fixture(p); shard=p/'train-00000.btd'
            shard.write_bytes(shard.read_bytes()*2)
            with self.assertRaisesRegex(ValueError,'trailing'):
                reconcile_records(p,*args)

if __name__=='__main__': unittest.main()
