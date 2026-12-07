"""Synthetic fixtures: no actual strength or training measurements."""
import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_compare as nc


def fixture_net(path,cp):
    h=16
    payload=np.zeros(768*h+h+16*h,dtype="<i2").tobytes()
    bias=round(cp*nc.QA**2*nc.QB/nc.SCALE)
    payload+=np.full(8,bias,dtype="<i4").tobytes()
    header=bytearray(128)
    struct.pack_into("<4sIIIIIIIiiiIQ",header,0,b"BTNN",1,1,1,768,h,8,1,255,64,400,0,len(payload))
    header[56:88]=hashlib.sha256(header[:56]+header[88:120]+payload).digest()
    path.write_bytes(header+payload)


def fixture_pack(path):
    path.mkdir()
    # kings on a1/h8, white to move, target +400cp and win.
    row=struct.pack("<Q16shBBI",(1<<0)|(1<<63),bytes([0xb5])+bytes(15),400,2,0,1)
    shard=path/"validation-000.btd"
    shard.write_bytes(row)
    manifest=dict(format="BTDATA1",record_bytes=32,rows={"validation":1},
                  files=[dict(file=shard.name,split="validation",rows=1,sha256=nc.digest(shard))])
    (path/"manifest.json").write_text(json.dumps(manifest))


class TestCompare(unittest.TestCase):
    def test_fixed_ranking_and_oracle(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            fixture_pack(d/"pack")
            fixture_net(d/"weak.bnn",-400)
            fixture_net(d/"strong.bnn",400)
            result=nc.compare(d/"pack",[d/"weak.bnn",d/"strong.bnn"])
            self.assertEqual(result["rows"],1)
            best=result["results"][0]
            self.assertTrue(best["network"].endswith("strong.bnn"))
            self.assertAlmostEqual(best["score_loss"],0,places=12)
            self.assertAlmostEqual(best["common_loss"],(.25*(1-nc.sigmoid(400)))**2)
            self.assertEqual(best["score_mae_cp"],0)

    def test_reject_corrupt_net(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"net"
            fixture_net(p,0)
            data=bytearray(p.read_bytes()); data[-1]^=1; p.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"checksum"):
                nc.load_network(p)

    def test_reject_corrupt_shard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            fixture_pack(p/"pack")
            fixture_net(p/"net",0)
            (p/"pack"/"validation-000.btd").write_bytes(bytes(32))
            with self.assertRaisesRegex(ValueError,"hash"):
                nc.compare(p/"pack",[p/"net"])

    def test_feature_mapping(self):
        data=struct.pack("<Q16shBBI",(1<<0)|(1<<63),bytes([0xb5])+bytes(15),-400,0,1,2)
        f,g,bucket,score,wdl=nc.decode(np.frombuffer(data,np.uint8).reshape(1,32))
        self.assertEqual(list(f[0][[0,63]]),[384+5*64+56,5*64+7])
        self.assertEqual(list(g[0][[0,63]]),[5*64,384+5*64+63])
        self.assertEqual((bucket[0],score[0],wdl[0]),(0,-400,0))


if __name__=="__main__":
    unittest.main()
