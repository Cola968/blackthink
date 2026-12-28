import hashlib, io, json, pathlib, tempfile, time, unittest
from types import SimpleNamespace
import zstandard as zstd
from scale import run, input_chunks, profile_reason, PROFILES, band, verify_prior_report, SOURCE, MILLION_SOURCE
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
    def million_fixture(self,p,compressed=False):
        first=b"{}\n"*100000
        extra=b'{"next":true}\n'
        src=p/"million"
        data=first+extra
        src.write_bytes(zstd.ZstdCompressor().compress(data) if compressed else data)
        prior={"schema":"BT_EXT_SCALE_PREFIX_V1","status":"QUARANTINE_NO_TRAINING",
               "target_reached":True,"row_target":100000,"raw_complete_rows":100000,"stop":"row_cap",
               "trainable_rows":0,"normalization_verified":False,"global_holdout_verified":False,
               "source_url":SOURCE,"source_license":"CC0-1.0","compression":"plain",
               "source_version":"fixture-1","source_locator":MILLION_SOURCE+"; prior 100k",
               "cluster_cap":8,"profile_parameters":PROFILES,"source_prefix_file_bytes":len(first),
               "source_prefix_sha256":hashlib.sha256(first).hexdigest()}
        receipt=p/"prior.json";receipt.write_bytes(json.dumps(prior).encode())
        a=SimpleNamespace(input=str(src),output=str(p/"out"),source_sha=hashlib.sha256(src.read_bytes()).hexdigest(),
                          source_version="fixture-1",source_locator=MILLION_SOURCE+"; new 1M",
                          compression="zstd" if compressed else "plain",rows=1000000,compressed_mib=2,decoded_mib=2,
                          seconds=30,cluster_cap=8,stage="million",prior_report=str(receipt),prior_report_sha=hashlib.sha256(receipt.read_bytes()).hexdigest())
        return a,src,receipt
    def test_million_prefix_plain_and_zstd(self):
        for compressed in (False,True):
            with tempfile.TemporaryDirectory() as d:
                a,src,_=self.million_fixture(pathlib.Path(d),compressed)
                self.assertEqual(verify_prior_report(a,src,time.monotonic())["verified_prefix_rows"],100000)
    def test_million_bad_prefix_and_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            a,src,prior=self.million_fixture(pathlib.Path(d))
            original=src.read_bytes()
            src.write_bytes(b"[]" + original[2:])
            with self.assertRaisesRegex(ValueError,"exact decoded 100k"):verify_prior_report(a,src,time.monotonic())
            src.write_bytes(original)
            prior.write_bytes(prior.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"prior report SHA"):verify_prior_report(a,src,time.monotonic())
    def test_million_stage_caps_and_no_write_without_gate(self):
        with tempfile.TemporaryDirectory() as d:
            a,src,_=self.million_fixture(pathlib.Path(d))
            a.prior_report_sha=None
            with self.assertRaisesRegex(ValueError,"pinned prior"):run(a)
            self.assertFalse(pathlib.Path(a.output).exists())
            a.seconds=601
            with self.assertRaisesRegex(ValueError,"stage limits"):run(a)
            a.seconds=600;a.decoded_mib=2049
            with self.assertRaisesRegex(ValueError,"stage limits"):run(a)
            a.decoded_mib=2048;a.compressed_mib=2049
            with self.assertRaisesRegex(ValueError,"stage limits"):run(a)
if __name__=="__main__":unittest.main()
