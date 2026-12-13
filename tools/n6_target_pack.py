#!/usr/bin/env python3
"""Build the *targeted* 15 % source pack from a separate, independent native selfplay pack (same teacher).

Input : a pack produced by `n6_scale100.py pack` from a *second* campaign root (different seed, own game ids).
Output: BTDATA1 pack (train/validation shards + manifest incl. teacher provenance) that `n6_mix_packs.py` accepts as
        `--targeted`.  Labels are untouched (native score_cp of the same teacher); rows are only SELECTED.

Selection is by generic, position-independent structural categories computed from the stored position + label:
  threat    quiet defence: side to move (not in check) has a minor/major piece that is attacked by a cheaper piece or
            attacked and undefended
  king      king safety: sizeable enemy attack weight on the ring of either king while enemy queen is on the board
  convert   conversion: stm clearly better (>=250 cp) with real material (winner non-pawn material >= 5)
  draw      draw defence: stm materially behind (>=1 pawn) but label |score| <= 60
  poison    poisoned pawn: stm can capture a pawn with a piece onto a square still attacked by the opponent, label >= -150
  (flat-vs-deep discrepancy cannot be derived from stored rows; its quota is redistributed and reported.)
No position/FEN hardcodes, no evaluation-suite positions (holdout exclusion is enforced again by n6_mix_packs).
"""
import argparse, hashlib, json, os, shutil, sys, tempfile, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROW = np.dtype([("a", "<u8"), ("b", "<u8"), ("c", "<u8"), ("score", "<i2"), ("wdl", "u1"), ("stm", "u1"), ("game", "<u4")])
CATS = ("threat", "king", "convert", "draw", "poison")
QUOTA = {"threat": .28, "king": .22, "convert": .22, "draw": .15, "poison": .13}   # discrepancy 0 % (not derivable)
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
CHUNK = 65536


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def board_of(rec):
    import chess
    a, b, c, score, wdl, stm, game = rec
    occ = int(a)
    raw = int(b) | (int(c) << 64)
    bd = chess.Board(None)
    k = 0
    for sq in range(64):
        if occ >> sq & 1:
            code = raw >> (4 * k) & 15
            k += 1
            if code > 11:
                return None, 0
            bd.set_piece_at(sq, chess.Piece(code % 6 + 1, chess.WHITE if code < 6 else chess.BLACK))
    bd.turn = chess.WHITE if stm == 0 else chess.BLACK
    return bd, int(score)


def classify_board(bd, score):
    import chess
    me = bd.turn
    them = not me
    mask = 0
    if bd.king(me) is None or bd.king(them) is None:
        return 0
    mat = {chess.WHITE: 0, chess.BLACK: 0}
    nonpawn = {chess.WHITE: 0, chess.BLACK: 0}
    queens = {chess.WHITE: 0, chess.BLACK: 0}
    for sq, p in bd.piece_map().items():
        v = VAL[p.piece_type]
        mat[p.color] += v
        if p.piece_type not in (1, 6):
            nonpawn[p.color] += v
        if p.piece_type == 5:
            queens[p.color] += 1
    diff = mat[me] - mat[them]
    check = bd.is_check()
    # threat: quiet defence
    if not check:
        for sq, p in bd.piece_map().items():
            if p.color != me or p.piece_type in (1, 6):
                continue
            att = bd.attackers(them, sq)
            if not att:
                continue
            cheapest = min(VAL[bd.piece_type_at(a)] if bd.piece_type_at(a) != 6 else 99 for a in att)
            if cheapest < VAL[p.piece_type] or not bd.is_attacked_by(me, sq):
                mask |= 1
                break
    # king safety (either king), enemy queen on board
    for ksq, own, foe in ((bd.king(me), me, them), (bd.king(them), them, me)):
        if not queens[foe]:
            continue
        weight = 0
        seen = set()
        ring = chess.SquareSet(chess.BB_KING_ATTACKS[ksq] | chess.BB_SQUARES[ksq])
        for rs in ring:
            for a in bd.attackers(foe, rs):
                if a in seen:
                    continue
                pt = bd.piece_type_at(a)
                if pt in (2, 3):
                    weight += 2
                elif pt == 4:
                    weight += 3
                elif pt == 5:
                    weight += 5
                seen.add(a)
        if weight >= 8:
            mask |= 2
            break
    if score >= 250 and nonpawn[me] >= 5 and diff >= 0:
        mask |= 4
    if diff <= -1 and abs(score) <= 60:
        mask |= 8
    if score >= -150:
        for mv in bd.generate_pseudo_legal_captures():
            tp = bd.piece_type_at(mv.to_square)
            fp = bd.piece_type_at(mv.from_square)
            if tp == 1 and fp not in (1, 6) and bd.is_attacked_by(them, mv.to_square) and bd.is_legal(mv):
                mask |= 16
                break
    return mask


def classify_chunk(data):
    a = np.frombuffer(data, dtype=ROW)
    out = np.zeros(len(a), dtype=np.uint8)
    for i in range(len(a)):
        bd, sc = board_of(a[i].tolist())
        if bd is not None:
            try:
                out[i] = classify_board(bd, sc)
            except Exception:
                out[i] = 0
    return out.tobytes()


def classify_file(pool, path):
    def chunks():
        with open(path, "rb") as f:
            while d := f.read(CHUNK * 32):
                yield d
    return np.frombuffer(b"".join(pool.imap(classify_chunk, chunks(), chunksize=1)), dtype=np.uint8)


def assign(mask):
    """single category per row, rarest first (priority order below)."""
    cat = np.full(len(mask), -1, dtype=np.int8)
    counts = {c: int(((mask >> i) & 1).sum()) for i, c in enumerate(CATS)}
    order = sorted(range(len(CATS)), key=lambda i: counts[CATS[i]])
    for i in order:
        sel = ((mask >> i) & 1).astype(bool) & (cat < 0)
        cat[sel] = i
    return cat, counts


def plan_quota(total, avail):
    """quota per category; shortfalls redistributed proportionally among categories with spare rows."""
    q = {c: int(total * QUOTA[c]) for c in CATS}
    for _ in range(10):
        short = 0
        for c in CATS:
            if q[c] > avail[c]:
                short += q[c] - avail[c]
                q[c] = avail[c]
        spare = {c: avail[c] - q[c] for c in CATS if avail[c] > q[c]}
        if not short or not spare:
            break
        tot = sum(QUOTA[c] for c in spare)
        for c in spare:
            q[c] = min(avail[c], q[c] + int(short * QUOTA[c] / tot))
    return q


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-pack", type=lambda s: Path(s).resolve(), required=True)
    ap.add_argument("--out", type=lambda s: Path(s).resolve(), required=True)
    ap.add_argument("--teacher-engine", type=lambda s: Path(s).resolve(), required=True)
    ap.add_argument("--teacher-net", type=lambda s: Path(s).resolve(), required=True)
    ap.add_argument("--train-rows", type=int, default=800_000, help="750k needed by the mix + safety margin for dedup")
    ap.add_argument("--validation-cap", type=int, default=60_000)
    ap.add_argument("--seed", type=int, default=6)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--exclusive-cpu-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.exclusive_cpu_confirmed:
        ap.error("CPU heavy; requires explicit exclusive CPU confirmation")
    if a.out.exists():
        raise FileExistsError(a.out)
    mf = a.source_pack / "manifest.json"
    m = json.loads(mf.read_text())
    if (m.get("schema"), m.get("format"), m.get("record_bytes")) != (1, "BTDATA1", 32):
        raise ValueError("unsupported source pack")
    rng = np.random.default_rng(a.seed)
    t0 = time.time()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".n6-target-", dir=a.out.parent))
    try:
        files = []
        report = {}
        with Pool(a.workers) as pool:
            for sp, total in (("train", a.train_rows), ("validation", a.validation_cap)):
                rows_f = [e for e in m["files"] if e["split"] == sp]
                masks = []
                for e in rows_f:
                    p = a.source_pack / e["file"]
                    if sha(p) != e["sha256"]:
                        raise ValueError("source shard changed")
                    masks.append(classify_file(pool, p))
                    print(json.dumps(dict(stage="classified", split=sp, file=e["file"], elapsed_s=round(time.time() - t0))), flush=True)
                allmask = np.concatenate(masks)
                cat, counts = assign(allmask)
                avail = {c: int((cat == i).sum()) for i, c in enumerate(CATS)}
                q = plan_quota(total, avail)
                pick = np.zeros(len(cat), dtype=bool)
                for i, c in enumerate(CATS):
                    idx = np.flatnonzero(cat == i)
                    if q[c]:
                        pick[rng.choice(idx, size=q[c], replace=False)] = True
                report[sp] = dict(rows=len(cat), matches=counts, assigned=avail, quota=q, selected=int(pick.sum()))
                # write selected rows in source order (mix shuffles later)
                off = 0
                buf = []
                n_out = 0
                k = 0
                for e, mk in zip(rows_f, masks):
                    arr = np.memmap(a.source_pack / e["file"], dtype=ROW, mode="r")
                    sel = pick[off:off + len(arr)]
                    buf.append(np.ascontiguousarray(arr[sel]))
                    off += len(arr)
                    del arr
                    if sum(len(b) for b in buf) >= 1_000_000:
                        data = np.concatenate(buf)
                        name = f"{sp}-{k:05}.btd"
                        data.tofile(tmp / name); files.append(dict(file=name, split=sp, rows=len(data), sha256=sha(tmp / name)))
                        k += 1; n_out += len(data); buf = []
                if buf and sum(len(b) for b in buf):
                    data = np.concatenate(buf)
                    name = f"{sp}-{k:05}.btd"
                    data.tofile(tmp / name); files.append(dict(file=name, split=sp, rows=len(data), sha256=sha(tmp / name)))
        sums = {sp: sum(e["rows"] for e in files if e["split"] == sp) for sp in ("train", "validation")}
        manifest = dict(schema=1, format="BTDATA1", record_bytes=32, rows=sums, files=files,
                        status="quarantine-not-training-approved", release_approved=False, seed=a.seed,
                        teacher_net_sha256=sha(a.teacher_net), teacher_engine_sha256=sha(a.teacher_engine),
                        teacher_score_field="score_cp", source_pack_manifest_sha256=sha(mf),
                        source_campaign_sha256=m.get("source_campaign_sha256"),
                        target_selection=dict(categories=list(CATS), quota_fraction=QUOTA,
                                              discrepancy_category="not derivable from stored rows; quota redistributed",
                                              report=report, tool=Path(__file__).name),
                        note="Rows selected from an independent selfplay campaign of the same teacher; labels unchanged.")
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
        os.replace(tmp, a.out)
        print(json.dumps(dict(stage="done", rows=sums, report=report, elapsed_s=round(time.time() - t0))), flush=True)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
