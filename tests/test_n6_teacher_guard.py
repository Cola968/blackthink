import hashlib,json,struct,tempfile,unittest,sys,os
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_teacher_guard import exact_prefix,check_active,check_float_init,metrics,validation_sample,exported_gate
from n6_active_warmstart import active_arrays,bnn_image,float_arrays
from n6_widen_nnue import read_bnn
from n6_training_reference import Net,pack_fen
def make_net(path,weights,provenance=b'\0'*32):
    w,b,o,bias=weights;nf,H=w.shape
    header=bytearray(128);arch=1 if nf==768 else 2
    struct.pack_into('<4sIIIIIIIiiiIQ',header,0,b'BTNN',arch,arch,arch,nf,H,8,1,255,64,400,0,0)
    header[88:120]=provenance
    path.write_bytes(bnn_image(header,weights,H))
    return path
def fixture():
    H=16
    return (np.zeros((768,H),dtype=np.int16),np.full(H,128,dtype=np.int16),
            np.zeros((8,2*H),dtype=np.int16),np.zeros(8,dtype=np.int32))
def synthetic_pack(root):
    fen='8/4k3/8/8/8/8/3K4/8 w - - 0 1'
    rows=b''.join(pack_fen(fen,score=90,wdl=255,game=i) for i in range(20))
    path=root/'validation.btd';path.write_bytes(rows)
    m={'format':'BTDATA1','record_bytes':32,'files':[{'file':path.name,'split':'validation','rows':20,'sha256':hashlib.sha256(rows).hexdigest()}],
       'rows':{'validation':20,'train':0}}
    mp=root/'manifest.json';mp.write_text(json.dumps(m))
    return hashlib.sha256(mp.read_bytes()).digest()

class GuardTests(unittest.TestCase):
    def test_exact_init_and_float_grid(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);t=make_net(p/'t.bnn',fixture())
            init=active_arrays(*fixture(),32,6)
            a=make_net(p/'a.bnn',init)
            self.assertEqual(check_active(read_bnn(t),read_bnn(a)),(16,32))
            model=dict(zip(('ft.weight','b0','w1','b1'),float_arrays(init)))
            self.assertEqual(check_float_init(t,model),(16,32))
            model['b0'][0]+=1/255
            with self.assertRaises(ValueError):check_float_init(t,model)
    def test_corrupted_pair_and_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);t=make_net(p/'t.bnn',fixture())
            init=active_arrays(*fixture(),32,6)
            init[0][0,16]+=1
            a=make_net(p/'a.bnn',init)
            with self.assertRaises(ValueError):check_active(read_bnn(t),read_bnn(a))
            init[0][0,0]+=1
            a=make_net(p/'a.bnn',init)
            with self.assertRaises(ValueError):exact_prefix(read_bnn(t),read_bnn(a))
    def test_validation_guard_rejects_worse_unchanged_large_drift(self):
        self.assertTrue(metrics([100]*20,[0]*20,[50]*20)['pass_guard'])
        self.assertFalse(metrics([100]*20,[0]*20,[0]*20)['pass_guard'])
        self.assertFalse(metrics([100]*20,[0]*20,[-50]*20)['pass_guard'])
        self.assertFalse(metrics([500]*20,[0]*20,[400]*20)['pass_guard'])
        self.assertFalse(metrics([100]*20,[0]*20,[50]*19+[501])['pass_guard'])
        with self.assertRaises(ValueError):metrics([0],[0],[float('nan')])
    def test_integer_export_guard_and_pack_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);t=make_net(p/'t.bnn',fixture());mh=synthetic_pack(p)
            a=active_arrays(*fixture(),32,6)
            identical=make_net(p/'identical.bnn',a,mh)
            self.assertFalse(exported_gate(t,identical,p)['pass_guard'])
            a[2][:,16]+=32 # added contribution only, approximately +50cp
            better=make_net(p/'better.bnn',a,mh)
            report=exported_gate(t,better,p)
            self.assertTrue(report['pass_guard'],report)
            self.assertFalse(report['release_approved'])
            self.assertEqual(report['n'],20)
            with self.assertRaises(ValueError):exported_gate(t,make_net(p/'wrong.bnn',a),p)
            with (p/'validation.btd').open('r+b') as f:f.write(b'\xff')
            with self.assertRaises(ValueError):exported_gate(t,better,p)
    def test_real_weights_when_supplied(self):
        teacher=os.environ.get('BT_TEACHER');active=os.environ.get('BT_ACTIVE');scratch=os.environ.get('BT_SCRATCH')
        if not (teacher and active and scratch):self.skipTest('set real local file paths')
        t=read_bnn(teacher);a=read_bnn(active)
        self.assertEqual(check_active(t,a),(256,512))
        model=dict(zip(('ft.weight','b0','w1','b1'),float_arrays(a[2:])))
        self.assertEqual(check_float_init(teacher,model),(256,512))
        with self.assertRaises(ValueError):exact_prefix(t,read_bnn(scratch))
        # No training and no use of development FENs.
        for fen in ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
                    '8/4k3/8/8/8/8/3K4/8 b - - 0 1'):
            self.assertEqual(Net(teacher).eval_fen(fen),Net(active).eval_fen(fen))
if __name__=='__main__':unittest.main()
