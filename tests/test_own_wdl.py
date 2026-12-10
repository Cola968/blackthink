import hashlib,json,struct,tempfile,unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from calibrate_own_wdl import fit,loss,probabilities,report,histograms

class WDL(unittest.TestCase):
    def test_recovers_synthetic_parameters(self):
        h=np.zeros((65536,3),dtype=np.int64)
        cp=np.arange(-1200,1201,40)
        h[cp+32768]=np.rint(50000*probabilities(cp,180,90)).astype(np.int64)
        r=fit(h);old=fit(h,fixed_k=400)
        self.assertAlmostEqual(r["scale_cp"],180,delta=4)
        self.assertAlmostEqual(r["draw_margin_cp"],90,delta=4)
        self.assertLess(loss(h,r["scale_cp"],r["draw_margin_cp"]),old["train_nll"])

    def pack(self,root,leak=False,unknown=False):
        files=[];rows={}
        for i,split in enumerate(("train","validation")):
            name=split+".btd"
            data=b"".join(struct.pack("<Q16shBBI",0,b"\0"*16,cp,255 if unknown else w,0,
                          game+(0 if leak else 100*i))
                          for game in range(10) for cp,w in [(-200,0),(0,1),(200,2)])
            (root/name).write_bytes(data)
            rows[split]=len(data)//32
            files.append(dict(file=name,split=split,rows=rows[split],sha256=hashlib.sha256(data).hexdigest()))
        (root/"manifest.json").write_text(json.dumps(dict(schema=1,format="BTDATA1",record_bytes=32,
                                       label_source="own",files=files,rows=rows)))
    def test_manifest_and_game_split(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);self.pack(p)
            h,m,d=histograms(p)
            self.assertEqual(m["train"]["classes"],[10,10,10])
            self.assertEqual(m["validation"]["games"],10)
            r=report(p,1,1)
            self.assertGreaterEqual(r["validation_nll_improvement"],0)
            self.pack(p,leak=True)
            with self.assertRaisesRegex(ValueError,"game ID leakage"):histograms(p)
            self.pack(p,unknown=True)
            with self.assertRaisesRegex(ValueError,"insufficient"):report(p,1,1)
            (p/"train.btd").write_bytes(b"corrupt")
            with self.assertRaises(ValueError):histograms(p)

if __name__=="__main__":unittest.main()
