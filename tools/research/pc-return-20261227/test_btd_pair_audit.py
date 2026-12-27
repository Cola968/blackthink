import hashlib,struct,tempfile,unittest
from pathlib import Path
import numpy as np
from btd_pair_audit import verify

class PairAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        d=Path(self.temp.name)
        self.a,self.b,self.ia,self.ib,self.m=[d/x for x in ("a.btd","b.btd","a.npy","b.npy","manifest.json")]
        self.m.write_text("{}")
        self.pin=hashlib.sha256(self.m.read_bytes()).hexdigest()
        self.write(0)
    def write(self,offset):
        def row(i,cp):return struct.pack("<Q16shBBI",3,bytes(16),cp,255,i%2,i)
        self.a.write_bytes(b"".join(row(i,i) for i in range(5)))
        self.b.write_bytes(b"".join(row(i,i+offset) for i in range(5)))
        for p in (self.ia,self.ib):np.save(p,np.arange(10,15,dtype="<u8"))
    def call(self):return verify(self.a,self.b,self.ia,self.ib,self.m,self.pin,chunk=2)
    def test_cp_only(self):
        self.write(50);r=self.call();self.assertEqual(r["cp_changed"],5);self.assertEqual(r["cp_mean_abs_difference"],50);self.assertFalse(r["training_authorized"])
    def test_invalid_non_cp(self):
        b=bytearray(self.b.read_bytes());b[26]=1;self.b.write_bytes(b)
        with self.assertRaisesRegex(ValueError,"non-score"):self.call()
    def test_wrong_membership(self):
        np.save(self.ib,np.array([10,11,12,13,16],dtype="<u8"))
        with self.assertRaisesRegex(ValueError,"membership"):self.call()
    def test_duplicate_across_chunks(self):
        for p in (self.ia,self.ib):np.save(p,np.array([10,11,11,13,14],dtype="<u8"))
        with self.assertRaisesRegex(ValueError,"duplicate"):self.call()
    def test_empty_truncated(self):
        self.b.write_bytes(b"")
        with self.assertRaises(ValueError):self.call()
        self.b.write_bytes(self.a.read_bytes()[:-1])
        with self.assertRaises(ValueError):self.call()
    def test_wrong_pin(self):
        self.m.write_text("changed")
        with self.assertRaisesRegex(ValueError,"SHA"):self.call()
    def test_invalid_wdl(self):
        for p in (self.a,self.b):
            b=bytearray(p.read_bytes());b[26]=3;p.write_bytes(b)
        with self.assertRaisesRegex(ValueError,"STM/WDL"):self.call()
if __name__=="__main__":unittest.main()
