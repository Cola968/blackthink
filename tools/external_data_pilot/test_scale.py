import hashlib, io, json, pathlib, tempfile, time, unittest
from types import SimpleNamespace
import zstandard as zstd
from scale import run, input_chunks, profile_reason, PROFILES, band
from test_pilot import sample
class TestScale(unittest.TestCase):
    def chunks(self,data,compressed=False,cap=10000):
        st={"stop":None,"decoded_bytes":0,"trailing_partial_bytes":None}
        out=list(input_chunks(io.BytesIO(data),compressed,cap,st,time.monotonic(),30))
        return out,st
    def test_complete_lines_offsets(self):
        r,st=self.chunks(b"a\nbc\npartial")
        self.assertEqual(r,[(0,b"a\n"),(2,b"bc\n")]);self.assertEqual(st["trailing_partial_bytes"],7)
        self.assertEqual(st["stop"],"source_prefix_eof")
    def test_decoded_cap(self):
        r,st=self.chunks(b"abc\ndef\n",cap=5)
        self.assertEqual(r,[(0,b"abc\n")]);self.assertEqual(st["decoded_bytes"],5)
        self.assertEqual(st["stop"],"decoded_cap")
    def test_zstd_sequential(self):
        data=zstd.ZstdCompressor().compress(b"a\nbc\n")+zstd.ZstdCompressor().compress(b"partial")
        r,st=self.chunks(data,compressed=True)
        self.assertEqual(r,[(0,b"a\n"),(2,b"bc\n")]);self.assertEqual(st["trailing_partial_bytes"],7)
    def test_profile_sensitivity(self):
        m={"depth":23,"knodes":500,"comparison_depth":21,"comparison_cp":13}
        self.assertIsNone(profile_reason(None,12,m,PROFILES["conservative"]))
        self.assertEqual(profile_reason(None,12,m,PROFILES["strict"]),"shallow")
        self.assertEqual(band(200,(100,200,500)),"<500")
    def test_full_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);f=p/"prefix.zst";q=sample();r=sample(q["fen"].replace("KQkq","-"))
            data="\n".join(map(json.dumps,[q,q,r]))+"\n"
            f.write_bytes(zstd.ZstdCompressor().compress(data.encode()))
            a=SimpleNamespace(input=str(f),output=str(p/"out"),source_sha=hashlib.sha256(f.read_bytes()).hexdigest(),source_version="SYNTHETIC",source_locator="SYNTHETIC",compression="zstd",rows=3,compressed_mib=1,decoded_mib=1,seconds=30,cluster_cap=8)
            m=run(a)
            self.assertEqual(m["raw_complete_rows"],3);self.assertEqual(m["candidate_rows"],1)
            self.assertEqual(m["candidate_reject"],{"exact_fen4_duplicate":1,"network_duplicate":1})
            self.assertEqual(m["raw_profile_sensitivity"]["conservative"]["accepted_raw"],3)
            self.assertEqual(m["raw_profile_sensitivity"]["strict"]["shallow"],3)
            self.assertTrue(m["target_reached"])
            self.assertEqual(m["trainable_rows"],0);self.assertFalse(list((p/"out").glob("*.btd")))
    def test_bad_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);f=p/"file";f.write_text("x")
            a=SimpleNamespace(input=str(f),output=str(p/"out"),source_sha="0"*64,source_version="SYNTHETIC",source_locator="SYNTHETIC",compression="plain",rows=1,compressed_mib=1,decoded_mib=1,seconds=30,cluster_cap=8)
            with self.assertRaises(ValueError):run(a)
            self.assertFalse((p/"out").exists())
if __name__=="__main__":unittest.main()
