import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import n4_opening_data_audit as a

class Audit(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); root=Path(self.tmp.name)
        self.raw=root/'raw'; self.exp=root/'export'; self.pack=root/'pack'; self.cfg=root/'trainer.json'
        for p in (self.raw/'games',self.exp,self.pack): p.mkdir(parents=True)
        config={'random_plies':8}; (self.raw/'config.json').write_bytes(a.canonical(config)); ch=a.sha(a.canonical(config)); games=[]
        # Sparse/non-contiguous IDs intentionally used to test lookup.
        for i,moves,result in [(10,['e2e4','c7c5','g1f3','d7d6'],'1-0'),(50,['d2d4','d7d5','c2c4','e7e6'],'0-1'),(80,['e2e4','e7e5'],'*')]:
            b=a.canonical({'index':i,'config_sha256':ch,'moves':moves,'result':result}); (self.raw/'games'/f'{i:09d}.json').write_bytes(b); games.append({'index':i,'sha256':a.sha(b)})
        eb=a.canonical({'source_config':config,'source_config_sha256':ch,'games':games}); (self.exp/'manifest.json').write_bytes(eb)
        self.manifest={'schema':1,'format':'BTDATA1','record_bytes':32,'source_manifest_sha256':a.sha(eb),'files':[],'rows':{}}
        self.shard('train',[(10,0,2),(10,1,0),(80,1,255)])
        self.shard('validation',[(50,1,2)])
        self.cfg.write_text(json.dumps({'lambda':0.25,'pack_manifest_sha256':a.sha((self.pack/'manifest.json').read_bytes())}))
    def shard(self,split,rows):
        b=b''.join(struct.pack('<24shBBI',b'\0'*24,0,w,s,g) for g,s,w in rows); name=split+'-000.btd'; (self.pack/name).write_bytes(b)
        self.manifest['files']=[e for e in self.manifest['files'] if e['split']!=split]+[{'file':name,'split':split,'rows':len(rows),'sha256':a.sha(b)}]; self.manifest['rows'][split]=len(rows); (self.pack/'manifest.json').write_bytes(a.canonical(self.manifest))
    def run_audit(self): return a.audit(self.raw,self.exp,self.pack,self.cfg)
    def test_weighted_rows_and_known_outcomes(self):
        r=self.run_audit(); t=r['splits']['train']; self.assertEqual(t['wdl_loss_draw_win_unknown'],[1,0,1,1]); self.assertEqual(t['games'],2); self.assertEqual(t['rows'],3); self.assertAlmostEqual(r['training_config']['effective_full_pack_wdl_weight'],1/6); self.assertEqual(t['first_pair_wdl']['e2e4 c7c5'],[1,0,1,0]); self.assertEqual(r['generated_prefixes']['1']['top'][0]['prefix'],'e2e4')
    def test_missing_game(self):
        self.shard('train',[(99,0,0)])
        with self.assertRaisesRegex(ValueError,'unknown packed game'): self.run_audit()
    def test_wrong_perspective(self):
        self.shard('train',[(10,1,2)])
        with self.assertRaisesRegex(ValueError,'WDL differs'): self.run_audit()
    def test_split_leakage(self):
        self.shard('validation',[(10,0,2)])
        with self.assertRaisesRegex(ValueError,'split leakage'): self.run_audit()
    def test_wrong_manifest(self):
        self.manifest['source_manifest_sha256']='bad'; (self.pack/'manifest.json').write_bytes(a.canonical(self.manifest))
        with self.assertRaisesRegex(ValueError,'provenance'): self.run_audit()
    def test_raw_tamper(self):
        (self.raw/'games'/'000000010.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'game hash'): self.run_audit()
    def test_shard_tamper(self):
        p=self.pack/'train-000.btd'; b=bytearray(p.read_bytes()); b[0]=1; p.write_bytes(b)
        with self.assertRaisesRegex(ValueError,'checksum'): self.run_audit()
    def test_trainer_pack_binding(self):
        self.cfg.write_text('{"lambda":0.25,"pack_manifest_sha256":"bad"}')
        with self.assertRaisesRegex(ValueError,'trainer config / pack'): self.run_audit()
    def test_raw_only(self):
        r=a.audit(self.raw,self.exp); self.assertEqual(r['games'],3); self.assertNotIn('splits',r)
if __name__=='__main__': unittest.main()
