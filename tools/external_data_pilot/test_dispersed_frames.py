"""Synthetic tests: no network or private project inputs."""
import dataclasses
import json
import random
import struct
import unittest
from unittest import mock
import zstandard as zstd

import dispersed_frames as d

FEN = "4k3/8/8/8/8/8/8/4K3 w - -"
ROW = {"fen": FEN, "evals": [{"depth":24, "knodes":1000,
                              "pvs":[{"cp":1,"line":"e1d1"}]}]}
def fixture():
    # Deliberately broken fragments on both boundaries.
    raw=b'not JSON\n'+json.dumps(ROW).encode()+b'\n'+json.dumps(ROW).encode()+b'\nfragment'
    compressed=zstd.ZstdCompressor(write_checksum=True).compress(raw)
    next_compressed=100
    body=(d.SKIP_HEADER+struct.pack("<I",len(compressed))+compressed+
          d.SKIP_HEADER+struct.pack("<I",next_compressed)+d.ZSTD_MAGIC)
    f=d.Frame(0,len(compressed),d.sha(body),d.sha(compressed),d.sha(raw),len(raw),2,next_compressed)
    return raw,body,f

class DispersedTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(sum(f.length for f in d.FRAMES),18847034)
        self.assertEqual([f.end for f in d.FRAMES],[5682682,1772233878,19726079481])
    def test_roundtrip(self):
        raw,body,f=fixture()
        self.assertEqual(d.verify_frame(body,f),raw)
        chosen=d.sample_interior(raw,f,random.Random(d.SEED))
        self.assertEqual(len(chosen),2)
        self.assertEqual([x["interior_row_index"] for x in chosen],[0,1])
        self.assertTrue(all(x["record"]==ROW for x in chosen))
    def test_hash_mutation(self):
        _,body,f=fixture()
        with self.assertRaises(d.VerificationError):
            d.verify_frame(body[:-1]+b'x',f)
    def test_next_header_mutation_even_if_hash_matches(self):
        _,body,f=fixture()
        bad=body[:-1]+b'x'
        with self.assertRaises(d.VerificationError):
            d.verify_frame(bad,dataclasses.replace(f,range_sha=d.sha(bad)))
    def test_checksum_mutation_with_updated_hashes(self):
        _,body,f=fixture()
        bad=bytearray(body); bad[12+f.compressed-1]^=1; bad=bytes(bad)
        with self.assertRaises(d.VerificationError):
            d.verify_frame(bad,dataclasses.replace(f,range_sha=d.sha(bad),
                                                  frame_sha=d.sha(bad[12:12+f.compressed])))
    def test_raw_cap(self):
        _,body,f=fixture()
        with self.assertRaises(d.VerificationError):
            d.verify_frame(body,dataclasses.replace(f,raw_size=d.MAX_DECODED+1))
    def test_reject_missing_grouped_pv(self):
        raw,_,f=fixture()
        broken=raw.replace(b'"pvs"',b'"missing"')
        with self.assertRaises(d.VerificationError):
            d.sample_interior(broken,f,random.Random(d.SEED))
    def test_reject_invalid_interior_even_if_unsampled(self):
        raw,_,f=fixture()
        lines=raw.split(b'\n'); lines[2]=b'invalid'
        with mock.patch.object(d,"SAMPLE_COUNT",1):
            with self.assertRaises(d.VerificationError):
                d.sample_interior(b'\n'.join(lines),f,random.Random(d.SEED))
    def test_http(self):
        f=d.FRAMES[1]
        headers={"ETag":d.ETAG,"Last-Modified":d.LAST_MODIFIED,
                 "Content-Length":str(f.length),
                 "Content-Range":f"bytes {f.offset}-{f.end}/{d.TOTAL}"}
        d.validate_http(206,headers,d.URL,f)
        for key in headers:
            bad=dict(headers); bad[key]="wrong"
            with self.assertRaises(d.VerificationError):
                d.validate_http(206,bad,d.URL,f)
        with self.assertRaises(d.VerificationError):
            d.validate_http(200,headers,d.URL,f)
        with self.assertRaises(d.VerificationError):
            d.validate_http(206,headers,"https://other.invalid/",f)
        with self.assertRaises(d.VerificationError):
            d.validate_http(206,headers,d.URL,dataclasses.replace(f,offset=1))
    def test_phase(self):
        self.assertEqual(d.phase(FEN),"end")
        self.assertEqual(d.phase("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"),"opening_like")
        self.assertEqual(d.phase("r3k2r/8/8/8/8/8/8/R3K2R w KQkq -"),"middle")

if __name__ == "__main__":
    unittest.main()
