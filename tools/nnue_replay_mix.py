"""Deterministic replay blend from two audited own-label BTDATA1 packs.

New training rows take precedence; old train replay never enters validation.
New validation excludes every position previously present in old training.
The result is a separate immutable pack; D1-D6 must be rerun before use.
"""
import argparse
import json
from pathlib import Path
import tempfile
import numpy as np
from nnue_pack import audit_pack, file_digest, canonical, atomic_text

CHUNK = 250_000


def keys(rows):
    a = np.empty((len(rows), 25), dtype=np.uint8)
    a[:, :24] = rows[:, :24]
    a[:, 24] = rows[:, 27]
    return a.view("V25").ravel()


def absent(rows, sorted_keys):
    keep = np.empty(len(rows), dtype=bool)
    for i in range(0, len(rows), CHUNK):
        k = keys(rows[i:i+CHUNK])
        ix = np.searchsorted(sorted_keys, k)
        found = ix < len(sorted_keys)
        found[found] = sorted_keys[ix[found]] == k[found]
        keep[i:i+len(k)] = ~found
    return keep


def load_verified(pack, qc):
    manifest = json.loads((pack/"manifest.json").read_text())
    if manifest.get("label_source") != "own" or manifest.get("teacher_manifest_sha256") is not None:
        raise ValueError("only own Blackthink labels allowed")
    if manifest.get("source_manifest_file"):
        if file_digest(pack/manifest["source_manifest_file"]) != manifest["source_manifest_sha256"]:
            raise ValueError("source provenance mismatch")
    report = json.loads(qc.read_text())
    verified, rows, unique, dup, overlap = audit_pack(pack, keep_records=True)
    gates = report.get("gates", {})
    if (report.get("pack_manifest_sha256") != verified["manifest_sha256"] or
        report.get("all_gates_pass") is not True or len(gates) != 6 or
        {k[:2] for k in gates} != {f"D{i}" for i in range(1,7)} or
        not all(v is True for v in gates.values()) or any(dup.values()) or overlap or
        any(not len(r) for r in rows.values())):
        raise ValueError("input pack needs passed D1-D6, nonempty splits and exact dedup")
    return verified, rows, unique


def mix(old, new, old_qc, new_qc, out, *, fraction=.25, seed=2):
    if not .2 <= fraction <= .3:
        raise ValueError("replay fraction must be 20–30%")
    old, new, out = map(Path,(old,new,out))
    old_qc, new_qc = map(Path,(old_qc,new_qc))
    if old.resolve() == new.resolve() or out.exists():
        raise ValueError("two different packs and a new output directory required")
    if any(p.resolve() in out.resolve().parents for p in (old,new)):
        raise ValueError("output must not be within an input pack")
    ov, o, ok = load_verified(old,old_qc)
    nv, n, nk = load_verified(new,new_qc)
    if ov["manifest_sha256"] == nv["manifest_sha256"]:
        raise ValueError("new pack equals old pack")
    # Keep fresh validation only: exclude all prior training positions, even
    # those not sampled for this round. Prefer fresh teacher labels in train.
    fresh_val = n["validation"][absent(n["validation"],ok["train"])]
    # Retain isolation from new validation even for rows dropped above.
    new_keys = np.union1d(nk["train"],nk["validation"])
    eligible = np.flatnonzero(absent(o["train"],new_keys))
    requested = round(len(n["train"])*fraction/(1-fraction))
    if not 0 < requested <= len(eligible) or not len(fresh_val):
        raise ValueError("insufficient distinct replay or fresh validation rows")
    selected = np.sort(np.random.default_rng(seed).choice(eligible, requested, replace=False))
    replay = o["train"][selected]
    # Game indices belong to a campaign and can collide across campaigns.
    # Reserve a separate range for replay, without changing label bytes.
    ids = replay[:,28:32].copy().view("<u4").ravel().astype(np.uint64)
    max_new = max(int(r[:,28:32].copy().view("<u4").max()) for r in n.values())
    if int(ids.max()) + max_new + 1 > 0xffffffff:
        raise ValueError("game ID range would overflow uint32")
    replay[:,28:32] = (ids+max_new+1).astype("<u4").view(np.uint8).reshape(-1,4)
    actual = len(replay)/(len(n["train"])+len(replay))
    if not .2 <= actual <= .3:
        raise ValueError("achieved replay fraction outside bounds")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="replay-",dir=out.parent) as tmp:
        root=Path(tmp)/"pack";root.mkdir()
        sources = {
            "old_manifest_sha256":ov["manifest_sha256"],
            "new_manifest_sha256":nv["manifest_sha256"],
            "old_qc_sha256":file_digest(old_qc),"new_qc_sha256":file_digest(new_qc),
            "old_train_rows":len(replay),"new_train_rows":len(n["train"]),
            "requested_old_fraction":fraction,"actual_old_fraction":actual,
            "seed":seed,"old_game_id_offset":max_new+1,
            "fresh_validation_rows":len(fresh_val),
            "validation_excluded_prior_train":len(n["validation"])-len(fresh_val),
            "eligible_old_train":len(eligible),
        }
        atomic_text(root/"replay-source.json",canonical(sources))
        files=[]
        for name, split, rows in (("train-000.btd","train",n["train"]),
                                  ("train-001.btd","train",replay),
                                  ("validation-000.btd","validation",fresh_val)):
            path=root/name
            with path.open("wb") as stream:
                for i in range(0,len(rows),CHUNK):
                    stream.write(rows[i:i+CHUNK].tobytes())
            files.append(dict(file=name,split=split,rows=len(rows),source_rows=len(rows),sha256=file_digest(path)))
        total=len(n["train"])+len(replay)+len(fresh_val)
        black=sum(int(r[:,27].sum()) for r in (n["train"],replay,fresh_val))
        manifest=dict(schema=1,format="BTDATA1",record_bytes=32,dedup="network",
            label_source="own",teacher_manifest_sha256=None,source_manifest_file="replay-source.json",
            source_manifest_sha256=file_digest(root/"replay-source.json"),packer_sha256=file_digest(__file__),
            rows={"train":len(n["train"])+len(replay),"validation":len(fresh_val)},files=files,
            dropped={"network_duplicate":0},stm_black_fraction=round(black/total,4),
            replay=sources)
        atomic_text(root/"manifest.json",canonical(manifest))
        audit_pack(root)
        for pack,v in ((old,ov),(new,nv)):
            if file_digest(pack/"manifest.json") != v["manifest_sha256"]:
                raise ValueError("input changed during mix")
        root.rename(out)
    return manifest


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("old","new","old-qc","new-qc","out"):
        p.add_argument("--"+key,required=True,type=Path)
    p.add_argument("--fraction",type=float,default=.25)
    p.add_argument("--seed",type=int,default=2)
    a=p.parse_args()
    print(json.dumps(mix(a.old,a.new,a.old_qc,a.new_qc,a.out,fraction=a.fraction,seed=a.seed),indent=2))
