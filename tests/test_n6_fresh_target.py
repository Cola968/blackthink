"""Selector integrity test using archived smoke data, synthetic warm40 metadata.
This tests selection only, not the strength or depth of real production labels."""
import json,shutil,sys,tempfile,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_fresh_target import classify,select,sha
ROOT=Path(__file__).resolve().parents[1]/'build'
class Fresh(unittest.TestCase):
    def test_select(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);src=d/'src';shutil.copytree(ROOT/'smoke-v2-pack',src)
            cfg=json.loads((ROOT/'smoke-v2/campaign.json').read_text())
            broad=d/'broad.json';broad.write_text(json.dumps(cfg))
            deep=d/'deep.json';cfg.update(profile='warm40',seed=991,deep_percent=0);deep.write_text(json.dumps(cfg))
            m=json.loads((src/'manifest.json').read_text());m['source_campaign_sha256']=sha(deep);(src/'manifest.json').write_text(json.dumps(m))
            out=d/'target';r=select(src,deep,broad,ROOT/'exclusions.hex',out,100,10)
            self.assertEqual(r['rows'],{'train':100,'validation':10})
            for e in r['files']:
                rows=np.fromfile(out/e['file'],dtype='u1').reshape(-1,32)
                self.assertTrue(np.all(classify(rows)>0))
                self.assertEqual(len(rows),e['rows'])
                self.assertEqual(sha(out/e['file']),e['sha256'])
                original=set((src/e['file']).read_bytes()[i:i+32] for i in range(0,(src/e['file']).stat().st_size,32))
                self.assertTrue(all(bytes(row) in original for row in rows))
            with self.assertRaises(ValueError):select(src,deep,broad,ROOT/'exclusions.hex',d/'short',999999,10)
            cfg['net_sha256']='bad';deep.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):select(src,deep,broad,ROOT/'exclusions.hex',d/'bad',100,10)
if __name__=='__main__':unittest.main()
