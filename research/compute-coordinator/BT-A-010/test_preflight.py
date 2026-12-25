import pathlib,tempfile,hashlib,struct,unittest,numpy as np
from checkpoint_preflight import check_arrays,read_export,verify_export,GuardError,QA,QB,D
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1]
def state():return {'ft.weight':np.zeros((769,16),np.float32),'b0':np.zeros(16,np.float32),'w1':np.zeros((8,32),np.float32),'b1':np.zeros(8,np.float32)}
def encode(q,path,feature_set=1,scheme=0):
 nf,H=q['l0w'].shape;payload=q['l0w'].astype('<i2').tobytes()+q['l0b'].astype('<i2').tobytes()+q['l1w'].astype('<i2').tobytes()+q['l1b'].astype('<i4').tobytes();h=bytearray(128);ver=1 if nf==768 else 2;struct.pack_into('<4sIIIIIIIiiiIQ',h,0,b'BTNN',ver,ver,feature_set,nf,H,8,1,QA,QB,400,scheme,len(payload));h[56:88]=hashlib.sha256(bytes(h[:56])+bytes(h[88:120])+payload).digest();path.write_bytes(bytes(h)+payload)
class Tests(unittest.TestCase):
 def test_valid(self):
  q=check_arrays(state());self.assertEqual(q['l0w'].shape,(768,16));self.assertTrue(all(not np.any(v) for v in q.values()))
 def test_synthetic_nonfinite_and_cast_overflows(self):
  for key in state():
   for value in (np.nan,np.inf,-np.inf,np.finfo(np.float32).max):
    with self.subTest(key=key,value=value):
     s=state();s[key].flat[0]=value
     with self.assertRaises(GuardError):check_arrays(s)
 def test_ties_even(self):
  s=state();s['w1'][0,:4]=np.array([.5,1.5,-.5,-1.5],np.float32)/64;q=check_arrays(s);np.testing.assert_array_equal(q['l1w'][0,:4],[0,2,0,-2])
 def test_bad_shape(self):
  s=state();s['b0']=np.zeros(15,np.float32)
  with self.assertRaises(GuardError):check_arrays(s)
 def test_bad_pad(self):
  s=state();s['ft.weight'][-1,0]=1e-8
  with self.assertRaises(GuardError):check_arrays(s)
 def test_virtual_unfolded(self):
  s=state();s['vft']=np.zeros((768,16),np.float32)
  with self.assertRaises(GuardError):check_arrays(s)
 def test_integer_not_float(self):
  s=state();s['b0']=np.zeros(16,np.int16)
  with self.assertRaises(GuardError):check_arrays(s)
 def test_clip_and_accumulator_bounds(self):
  for key,value in [('ft.weight',4),('w1',3),('b1',1000)]:
   s=state();s[key].flat[0]=value
   with self.assertRaises(GuardError):check_arrays(s)
 def test_narrow_integer_accumulator_arithmetic(self):
  from checkpoint_preflight import validate_q
  q={k:v.astype(np.int16 if k!='l1b' else np.int32) for k,v in check_arrays(state()).items()};q['l0w'][0,0]=1000
  with self.assertRaises(GuardError):validate_q(q)
 def test_exact_export_and_all_layers_tamper(self):
  q=check_arrays(state())
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td)/'test.bnn';encode(q,p);self.assertEqual(verify_export(q,p,1,0)['payload_arrays_verified'],4)
   for layer in q:
    changed={k:v.copy() for k,v in q.items()};changed[layer].flat[0]=1;encode(changed,p)
    with self.subTest(layer=layer),self.assertRaises(GuardError):verify_export(q,p,1,0)
 def test_bad_checksum(self):
  q=check_arrays(state())
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td)/'test.bnn';encode(q,p);b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
   with self.assertRaises(GuardError):read_export(p)
 def test_actual_six_integer_grid_technical_roundtrips(self):
  fs=[B/'gen17-recovery/gen13-c0.bnn',P.parent/'BT-A-007/b500-s1.bnn',P.parent/'BT-A-007/b500-s2.bnn',P.parent/'BT-A-004/deep80-s1.bnn',P.parent/'BT-A-004/deep80-s2.bnn',B/'gen17-recovery/n7a-mirror-seed1.bnn'];expected=['134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96','1e1477c1933f478c34d29931efa6a2f339cfbd6265fbe34f8d91bd0cba912e03','5449b19cbcdd5f7e9a3f0412c61a8901ce47bf17bcecfbd76f6fed7caec3acf5','41f472945cad25096c271de7c03477673f536efe568b20c58cacc16b99acc4d3','d08ff3f1dbf4091d2e91322450bacbffa9c02df756c59886bf43f1703e8b7946','1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9']
  for f,h in zip(fs,expected):
   with self.subTest(net=f.name):
    self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),h);q,m=read_export(f);pad=np.zeros((1,q['l0w'].shape[1]),np.float32);s={'ft.weight':np.vstack([(q['l0w']/QA).astype(np.float32),pad]),'b0':(q['l0b']/QA).astype(np.float32),'w1':(q['l1w']/QB).astype(np.float32),'b1':(q['l1b']/D).astype(np.float32)};self.assertEqual(verify_export(check_arrays(s),f,m['feature_set'],m['scheme'])['payload_arrays_verified'],4)
if __name__=='__main__':unittest.main()
