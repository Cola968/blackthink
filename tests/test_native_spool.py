"""Integration check: raw native spool vs independent python-chess replay."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import json
import chess

RECORD=struct.Struct("<Q16shBBI")

def oracle(g, include_unfinished):
    b=chess.Board()
    samples={x["ply"]:x for x in g["samples"]}
    rows=[]
    for ply,u in enumerate(g["moves"]):
        m=b.parse_uci(u)
        x=samples.get(ply)
        if x and x["cp"] is not None and abs(x["cp"])<=1000 and not b.is_check() and not b.is_capture(m) and not m.promotion:
            nib=bytearray(16)
            for k,(sq,p) in enumerate(sorted(b.piece_map().items())):
                nib[k//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(k%2))
            rows.append((int(b.occupied),bytes(nib),x["cp"],int(not b.turn)))
        b.push(m)
    result=b.outcome(claim_draw=True) # self-play contract, NOT tournament SPRT
    if not result and not include_unfinished:return b""
    def wdl(stm):
        if not result:return 255
        return 1 if result.winner is None else 2 if result.winner == (stm==0) else 0
    return b"".join(RECORD.pack(occ,nib,cp,wdl(stm),stm,g["index"]) for occ,nib,cp,stm in rows)

class TestSpool(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("BT_SELFPLAY"),"build bt_selfplay and set BT_SELFPLAY")
    def test_exact_bytes(self):
        for include in (False,True):
            with tempfile.TemporaryDirectory() as td:
                spool=Path(td)/"spool.btd"
                args=[os.environ["BT_SELFPLAY"],"--nodes","100","--hash","1",
                      "--random-plies","2","--max-plies","300","--sample-every","3",
                      "--packed-spool",str(spool)]
                if include:args.append("--pack-include-unfinished")
                openings="0 e2e4 e7e5\n1 d2d4 d7d5\n2 g1f3 g8f6\n3 f2f3 e7e5 g2g4 d8h4\n"
                r=subprocess.run(args,input=openings,text=True,capture_output=True,check=True,timeout=60)
                expected=b"".join(oracle(json.loads(x),include) for x in r.stdout.splitlines())
                self.assertEqual(spool.read_bytes(),expected)
                self.assertGreater(len(expected),0)
                self.assertTrue(any(expected[i+26]!=255 for i in range(0,len(expected),32)))
                bad=subprocess.run(args,input="",text=True,capture_output=True)
                self.assertNotEqual(bad.returncode,0)

if __name__=="__main__":unittest.main()
