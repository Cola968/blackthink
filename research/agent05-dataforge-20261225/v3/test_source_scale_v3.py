import sys,unittest,json,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import source_scale_v3 as s
class T(unittest.TestCase):
 def test_exact_gzip_raw_and_lossless(self):
  m=s.source.load(Path.cwd());r={'stdout_utf8':'{"moves":["e2e4","e7e5"],"stats":{"seconds_fast":0.125}}\n','stderr_utf8':'','batch':0,'raw_stdout_sha256':'test'};z=s.encode_raw(m,r);self.assertEqual(s.decode_raw(m,z),r);self.assertEqual(z,s.encode_raw(m,r));self.assertEqual(gzip.decompress(z),m.canon(r)+b'\n')
 def test_profiles_fixed_disjoint(self):
  a,b=s.PROFILES.values();self.assertLess(a[0]+a[1],b[0]-10000);self.assertLess(b[0]+b[1],2600999000)
  for seed,attempts,train,dev,cap in (a,b):self.assertEqual(train%128,0);self.assertEqual(train%8,0);self.assertEqual(dev%8,0);self.assertGreater(cap,0)
 def test_initial_full_cap_preserved(self):
  m=s.source.load(Path.cwd());s.configure(m,'scale30');x=m.preflight(Path.cwd(),initial=True);self.assertEqual(x['required'],3225944064);self.assertEqual(x['floor'],2*1024**3);self.assertEqual(x['reserve'],640*1024**2)
  m=s.source.load(Path.cwd());s.configure(m,'scale24');x=m.preflight(Path.cwd(),initial=True);self.assertEqual(x['required'],3170893824)
 def test_corrupt_gzip_reject(self):
  m=s.source.load(Path.cwd());z=s.encode_raw(m,{'batch':0});with_bad=z[:-1]+bytes([z[-1]^255]);
  with self.assertRaises((ValueError,OSError,EOFError)):s.decode_raw(m,with_bad)
if __name__=='__main__':unittest.main()
