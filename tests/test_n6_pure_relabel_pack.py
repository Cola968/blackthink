"""Small end-to-end fixtures: exact teacher labels, game split and rejection."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import n6_pure_relabel_pack as pure

def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); pack=root/"old";pack.mkdir()
        # Real record layout. Two kings and a white pawn on unique squares.
        raw=[]
        for i in range(32):
            pawn=8+i
            occ=(1<<0)|(1<<63)|(1<<pawn)
            raw.append(struct.pack("<Q16shBBI",occ,bytes([5,11])+bytes(14),
                       -900+i,i%3,i%2,i//2))
        # Shard coordinates deliberately interleaved; labels reversed.
        for sh in (0,1):
            f=pack/f"train-{sh}.btd";f.write_bytes(b"".join(raw[sh*16:(sh+1)*16]))
        # Source validation inaccessible by design: must not be used by A0.
        m={"format":"BTDATA1","record_bytes":32,"files":[
            {"file":f"train-{sh}.btd","split":"train","rows":16,
             "sha256":pure.sha(pack/f"train-{sh}.btd")} for sh in (0,1)]+
            [{"file":"not-read-validation.btd","split":"validation","rows":100,"sha256":"0"*64}]}
        (pack/"manifest.json").write_text(json.dumps(m))
        selection=root/"selection.npz"
        order=np.random.default_rng(16).permutation(32)
        np.savez(selection,shard=order//16,row=order%16,category=order%5)
        label=root/"labels.jsonl"
        def write_labels(ids):
            label.write_text("".join(json.dumps({"selection_index":int(i),"teacher_cp":int(300+order[i])})+"\n" for i in ids))
        write_labels(reversed(range(32)))
        exclusion=raw[int(order[2])][:24]+raw[int(order[2])][27:28]
        excl=root/"excluded.hex";excl.write_text(exclusion.hex()+"\n")
        eng=root/"teacher.exe";eng.write_bytes(b"test teacher, not executable")
        net=root/"teacher.bnn";net.write_bytes(b"test teacher, not network")
        meta=root/"run.json";meta.write_text("{}")
        a=argparse.Namespace(pack=pack,pack_sha=pure.sha(pack/"manifest.json"),selection=selection,
             selection_sha=pure.sha(selection),expected_count=32,teacher_engine=eng,engine_sha=pure.sha(eng),
             teacher_net=net,net_sha=pure.sha(net),labels=[label],index_field="selection_index",
             score_field="teacher_cp",run_metadata=meta,out=root/"new",exclude_keys=[excl],
             validation_percent=30,seed=6)
        result=pure.run(a)
        assert result["rows"]["train"]+result["rows"]["validation"]==31
        assert result["excluded_assessment_rows"]==1
        games={}
        byid={r[:24]+r[27:28]:(i,r) for i,r in enumerate(raw)}
        for e in result["files"]:
            data=(a.out/e["file"]).read_bytes()
            assert pure.sha(a.out/e["file"])==e["sha256"]
            for j in range(0,len(data),32):
                rec=data[j:j+32]; key=rec[:24]+rec[27:28]; i,source=byid[key]
                assert key!=exclusion and rec[:24]==source[:24] and rec[26:]==source[26:]
                assert struct.unpack_from("<h",rec,24)[0]==300+i
                game=struct.unpack_from("<I",rec,28)[0]
                assert games.setdefault(game,e["split"])==e["split"]
        for kind,bad in [("duplicate",[0]+list(range(32))),("missing",list(range(31)))]:
            write_labels(bad)
            a.out=root/kind
            try:pure.run(a)
            except ValueError:pass
            else:raise AssertionError(kind)
            assert not a.out.exists()
        write_labels(range(32)); a.out=root/"bad-hash"; a.selection_sha="0"*64
        try:pure.run(a)
        except ValueError:pass
        else:raise AssertionError("bad hash")
        print("PASS: raw score-only replacement, exact WDL/board/game retention, game split, exclusion, duplicate/missing/hash rejection")

if __name__=="__main__":main()
