import hashlib,json,pathlib,random,sys,tempfile,unittest
import numpy as np
import chess
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import nnue_pack as p
import nnue_dataqc as q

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
if __name__=="__main__":unittest.main()
