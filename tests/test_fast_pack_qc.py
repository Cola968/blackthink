import hashlib,json,pathlib,random,sys,tempfile,unittest
from unittest.mock import patch
import contextlib, io
import numpy as np
import chess
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import nnue_pack as p
import nnue_dataqc as q
import nnue_data as nd
from test_nnue_data import fixture

def make_pack(root,arrays,dedup="network"):
    files=[];rows={}
    for split,data in arrays.items():
        name=split+"-000.btd";b=b"".join(data);(root/name).write_bytes(b)
        files.append(dict(file=name,split=split,rows=len(data),sha256=hashlib.sha256(b).hexdigest()))
        rows[split]=len(data)
    (root/"manifest.json").write_text(json.dumps(dict(schema=1,format="BTDATA1",record_bytes=32,files=files,rows=rows,label_source="own",dedup=dedup)))

class FastPack(unittest.TestCase):
 def test_fen_parity(self):
    rng=random.Random(92123);n=0
    for _ in range(25):
      b=chess.Board()
      for i in range(160):
        if b.is_game_over():break
        sc=rng.randint(-32768,32767);wdl=rng.choice([0,1,2,255])
        self.assertEqual(p.pack_fen(b.fen(),sc,wdl,i),p.pack_board(b,sc,wdl,i))
        b.push(rng.choice(list(b.legal_moves)));n+=1
    self.assertGreater(n,3000)
 def test_valid_and_duplicates(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);b=chess.Board();a=p.pack_board(b,100,2,1);b.push_uci("e2e4");z=p.pack_board(b,-100,0,2)
      make_pack(root,{"train":[a],"validation":[z]})
      self.assertEqual(p.verify_pack(root)["rows"],{"train":1,"validation":1})
      make_pack(root,{"train":[a,a],"validation":[z]},"none")
      r,recs,keys,dups,overlap=p.audit_pack(root,keep_records=True)
      self.assertEqual(dups,{"train":1,"validation":0});self.assertEqual(overlap,0)
      c=bytearray(a);c[28:32]=(3).to_bytes(4,"little")
      make_pack(root,{"train":[a],"validation":[bytes(c)]},"none")
      self.assertEqual(p.audit_pack(root)[4],1)
      make_pack(root,{"train":[a],"validation":[bytes(c)]})
      with self.assertRaises(ValueError):p.verify_pack(root)
 def test_invalid_used_nibble_wdl_stm_and_checksum(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);a=p.pack_board(chess.Board(),1,1,1);b=chess.Board();b.push_uci("e2e4");v=p.pack_board(b,2,1,2)
      for offset,value in [(8,0xff),(26,4),(27,2)]:
        c=bytearray(a);c[offset]=value;make_pack(root,{"train":[bytes(c)],"validation":[v]})
        with self.assertRaises(ValueError):p.verify_pack(root)
      make_pack(root,{"train":[a],"validation":[v]});(root/"train-000.btd").write_bytes(bytes(32))
      with self.assertRaises(ValueError):p.verify_pack(root)
 def test_stats_against_scalar_reference(self):
    rng=random.Random(331);rows=[];b=chess.Board()
    for i in range(400):
      if b.is_game_over():b=chess.Board()
      rows.append(p.pack_board(b,rng.randint(-999,999),rng.choice([0,1,2,255]),i//5))
      b.push(rng.choice(list(b.legal_moves)))
    rec=np.frombuffer(b"".join(rows),dtype=np.uint8).reshape(-1,32)
    s=q.split_stats(rec)
    parsed=[p.unpack_record(x) for x in rows]
    pieces=np.array([len(x["pieces"]) for x in parsed]);scores=np.array([x["score_cp"] for x in parsed],dtype=np.float32)
    self.assertEqual(s["bucket_rows"],[int(np.sum(np.clip((pieces-2)//4,0,7)==k)) for k in range(8)])
    self.assertEqual(s["unknown_results"],sum(x["wdl"]==255 for x in parsed))
    self.assertAlmostEqual(s["score_cp"]["mean"],float(scores.mean()))
    self.assertEqual(s["rows_per_game_p50_p90_max"],[5,5,5])
 def test_parallel_source_and_pack_audit(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);source=root/"source";c,g=fixture()
      nd.atomic_text(source/"config.json",nd.canonical(c))
      nd.atomic_text(nd.game_path(source,0),nd.canonical(g))
      nd.export_dataset(source,root/"export",shards=2,validation_percent=50)
      self.assertEqual(nd.verify_dataset(root/"export",workers=1),nd.verify_dataset(root/"export",workers=2))
      p.pack(root/"export",root/"pack",workers=2)
      self.assertEqual(sum(p.verify_pack(root/"pack")["rows"].values()),4)
 def test_missing_opening_set_fails_d2(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);b=chess.Board();a=p.pack_board(b,100,2,1);b.push_uci("e2e4");z=p.pack_board(b,-100,0,2)
      make_pack(root,{"train":[a],"validation":[z]})
      args=["nnue_dataqc.py","--pack",str(root),"--out",str(root/"qc"),"--repo",str(root)]
      with patch.object(sys,"argv",args), patch.object(q,"opening_keys",return_value=(set(),[])), contextlib.redirect_stdout(io.StringIO()):
        q.main()
      self.assertFalse(json.loads((root/"qc.json").read_text())["gates"]["D2_no_opening_position_in_train"])
 def test_bucket_label_diagnostics(self):
    r=q.bucket_label_diagnostics(np.array([0,0,0,0,0,7]),np.array([500,400,-600,300,800,400]),np.array([1,0,2,255,2,2]))
    self.assertEqual(r[0]["score_ge_300_known"],3)
    self.assertEqual(r[0]["score_ge_300_draw"],1)
    self.assertEqual(r[0]["score_ge_300_loss"],1)
    self.assertEqual(r[0]["score_le_minus300_win"],1)
    self.assertEqual(r[0]["unknown"],1)
    self.assertEqual(r[7]["rows"],1)
if __name__=="__main__":unittest.main()
