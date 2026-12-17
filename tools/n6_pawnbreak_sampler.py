#!/usr/bin/env python3
"""Targeted pawn-break SELECTOR over BTDATA1 own-selfplay packs (32-byte records, see nnue_pack.py).

Selects rows only (JSONL: source file, row index, game_index, stratum). It never writes or relabels a pack; labels stay those of
the selfplay. Relabelling at a deeper budget is a separate later step (n6_budget_relabel.py).

Pawn-break (heuristic, same core as analysis/error_themes.py is_break): a legal pawn move of the side to move that is a capture, or
after which the moved pawn attacks an enemy pawn, or that vacates a file (no own pawn left on it) within one file of the enemy king.
Midgame proxy (ply is not stored): >= 20 pieces and >= 10 pawns. Castling rights are 0 and ep absent (not stored).
Strata = wing of the break pawn (queenside a-c, centre d-e, kingside f-h) x structure (open: a d/e file without pawns,
locked: a d/e pawn blocked head-on by an enemy pawn, semi: other). Equal quota per stratum; max rows per game_index; dedup by
network key (occ + nibbles + stm); exclusion of every key in exclude-keys.hex and of every FEN found in the diagnostic
artifacts (plus colour-mirrored variants of both). Chunk order is seeded-random, so the result is deterministic per --seed.
"""
import argparse, gzip, json, random, re, struct, sys
from pathlib import Path
import chess

REC = struct.Struct("<Q16shBBI")
WORK = Path(__file__).resolve().parents[2]
FEN_RE = re.compile(r"([pnbrqkPNBRQK1-8]{1,8}(?:/[pnbrqkPNBRQK1-8]{1,8}){7}) ([wb])\b")
WINGS = ("queenside", "centre", "kingside")
STRUCTS = ("open", "locked", "semi")
STRATA = [f"{w}:{s}" for w in WINGS for s in STRUCTS]


def key_of(rec):
    return rec[:24] + rec[27:28]


def mirror_key(k):
    occ = int.from_bytes(k[:8], "little")
    pcs = []
    for i, sq in enumerate(s for s in range(64) if occ >> s & 1):
        code = k[8 + i // 2] >> (4 * (i % 2)) & 15
        pcs.append((sq ^ 56, (code + 6) % 12))
    pcs.sort()
    nib = bytearray(16)
    for i, (_, code) in enumerate(pcs):
        nib[i // 2] |= code << (4 * (i % 2))
    return sum(1 << s for s, _ in pcs).to_bytes(8, "little") + bytes(nib) + bytes([1 - k[24]])


def fen_key(board_fen, stm):
    pcs = []
    for r, row in zip(range(7, -1, -1), board_fen.split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                pcs.append((8 * r + f, (0 if c.isupper() else 6) + "pnbrqk".index(c.lower())))
                f += 1
    pcs.sort()
    nib = bytearray(16)
    for i, (_, code) in enumerate(pcs):
        nib[i // 2] |= code << (4 * (i % 2))
    return sum(1 << s for s, _ in pcs).to_bytes(8, "little") + bytes(nib) + bytes([0 if stm == "w" else 1])


def read_text(p):
    op = gzip.open if p.suffix == ".gz" else open
    with op(p, "rt", encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def load_exclusions(hexfile, fen_paths):
    ex, nhex, nfen = set(), 0, 0
    if hexfile and Path(hexfile).exists():
        for line in Path(hexfile).read_text().split():
            k = bytes.fromhex(line)
            if len(k) != 25:
                raise ValueError("exclude key must be 25 bytes")
            ex.add(k); ex.add(mirror_key(k)); nhex += 1
    files = []
    for p in map(Path, fen_paths):
        files += [q for q in p.rglob("*") if q.is_file() and q.suffix in (".csv", ".json", ".jsonl", ".gz", ".epd", ".txt", ".tsv", ".fen")] if p.is_dir() else [p]
    for p in files:
        try:
            txt = read_text(p)
        except Exception:
            continue
        for b, s in FEN_RE.findall(txt):
            k = fen_key(b, s); ex.add(k); ex.add(mirror_key(k)); nfen += 1
    return ex, nhex, nfen, len(files)


def board_of(rec):
    occ, nib, score, wdl, stm, game = REC.unpack(rec)
    b = chess.Board(None)
    for i, sq in enumerate(s for s in range(64) if occ >> s & 1):
        code = nib[i // 2] >> (4 * (i % 2)) & 15
        if code > 11:
            return None, game
        b.set_piece_at(sq, chess.Piece(code % 6 + 1, chess.WHITE if code < 6 else chess.BLACK))
    b.turn = chess.WHITE if stm == 0 else chess.BLACK
    b.castling_rights = 0
    return b, game


def midgame_proxy(rec):
    occ, nib = struct.unpack_from("<Q16s", rec)
    n = bin(occ).count("1")
    if n < 20:
        return False
    p = sum(((x & 15) % 6 == 0) + ((x >> 4) % 6 == 0) for x in nib[: (n + 1) // 2]) - (n % 2 and (nib[n // 2] >> 4) % 6 == 0)
    return p >= 10


def structure(b):
    wp, bp = b.pieces(chess.PAWN, True), b.pieces(chess.PAWN, False)
    locked = False
    open_ = False
    for f in (3, 4):
        if not any(chess.square_file(s) == f for s in wp | bp):
            open_ = True
        for s in wp:
            if chess.square_file(s) == f and chess.square_rank(s) < 7 and b.piece_at(s + 8) == chess.Piece(chess.PAWN, False):
                locked = True
    return "open" if open_ else "locked" if locked else "semi"


def wing_of(f):
    return "queenside" if f <= 2 else "centre" if f <= 4 else "kingside"


def break_wings(b):
    """Set of wings in which the side to move has a pawn break (see module docstring)."""
    c = b.turn
    ksq = b.king(not c)
    own = b.pieces(chess.PAWN, c)
    out = set()
    for m in b.legal_moves:
        if b.piece_type_at(m.from_square) != chess.PAWN:
            continue
        hit = b.is_capture(m)
        if not hit:
            b.push(m)
            try:
                to = m.to_square
                hit = any(b.piece_type_at(t) == chess.PAWN and b.color_at(t) != c for t in b.attacks(to))
                if not hit and ksq is not None:
                    f = chess.square_file(m.from_square)
                    if not any(chess.square_file(s) == f for s in b.pieces(chess.PAWN, c)) and abs(f - chess.square_file(ksq)) <= 1:
                        hit = True
            finally:
                b.pop()
        if hit:
            out.add(wing_of(chess.square_file(m.from_square)))
    return out


def chunks(path, size):
    n = path.stat().st_size // 32
    return [(i, min(size, n - i)) for i in range(0, n, size)], n


def sample(files, excl, quota_per_stratum, cap, seed, chunk_rows=4096, max_scan=None):
    """files: list of Paths. Returns (selected list of dicts, stats). Deterministic for a given seed."""
    rng = random.Random(seed)
    work = []
    for p in files:
        cs, n = chunks(p, chunk_rows)
        work += [(p, s, c) for s, c in cs]
    rng.shuffle(work)
    quota = {s: quota_per_stratum for s in STRATA}
    got = {s: 0 for s in STRATA}
    per_game, seen, sel = {}, set(), []
    st = dict(scanned=0, midgame=0, excluded=0, dup=0, capped=0, nobreak=0, bad=0)
    for p, start, cnt in work:
        if all(got[s] >= quota[s] for s in STRATA) or (max_scan and st["scanned"] >= max_scan):
            break
        with open(p, "rb") as f:
            f.seek(start * 32)
            buf = f.read(cnt * 32)
        for j in range(cnt):
            rec = buf[32 * j: 32 * j + 32]
            st["scanned"] += 1
            if not midgame_proxy(rec):
                continue
            st["midgame"] += 1
            k = key_of(rec)
            if k in excl:
                st["excluded"] += 1; continue
            if k in seen:
                st["dup"] += 1; continue
            game = struct.unpack_from("<I", rec, 28)[0]
            if per_game.get(game, 0) >= cap:
                st["capped"] += 1; continue
            b, _ = board_of(rec)
            if b is None or b.king(True) is None or b.king(False) is None:
                st["bad"] += 1; continue
            ws = break_wings(b)
            if not ws:
                st["nobreak"] += 1; continue
            struct_t = structure(b)
            cands = [f"{w}:{struct_t}" for w in WINGS if w in ws and got[f"{w}:{struct_t}"] < quota[f"{w}:{struct_t}"]]
            if not cands:
                continue
            s = min(cands, key=lambda x: (got[x], x))  # fill the emptiest stratum first
            got[s] += 1; seen.add(k); per_game[game] = per_game.get(game, 0) + 1
            sel.append({"file": p.name, "source": str(p.parent.name), "row": start + j, "game_index": game, "stratum": s})
    st["per_stratum"] = got
    return sel, st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pack", nargs="+", default=[str(WORK / "gen2-run/pack-auto-9/train.btd")], help="BTDATA1 files (generation-9 own selfplay by default)")
    ap.add_argument("--exclude-keys", default=str(WORK / "gen2-run/exclude-keys.hex"))
    ap.add_argument("--exclude-fens", nargs="*", default=[str(WORK / "bt-nr/docs/V0.5/artifacts/n6-a8f-analysis"), str(WORK / "bt-nr/docs/V0.5/artifacts/n6-a8f-games"),
                    str(WORK / "bt-nr/docs/V0.5/artifacts/n6-midgame-themes")], help="files/dirs scanned for FEN strings (diagnostics, suites, SPRT openings)")
    ap.add_argument("--target", type=int, default=50000)
    ap.add_argument("--per-game-cap", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-scan", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    for p in a.pack:
        if "pack-auto-8" in str(p).replace("\\", "/"):
            sys.exit("refusing pack-auto-8 (see docs: independence argument uses generation 9 only)")
    if a.selftest:
        return selftest(a)
    excl, nh, nf, nfiles = load_exclusions(a.exclude_keys, a.exclude_fens)
    print(f"exclusions: {nh} hex keys, {nf} FENs from {nfiles} files, {len(excl)} keys incl. mirrors", file=sys.stderr)
    sel, st = sample([Path(p) for p in a.pack], excl, a.target // len(STRATA), a.per_game_cap, a.seed, max_scan=a.max_scan)
    out = Path(a.out or "pawnbreak-selection.jsonl")
    with open(out, "w") as f:
        for r in sel:
            f.write(json.dumps(r) + "\n")
    print(json.dumps({"selected": len(sel), **st}))


def selftest(a):
    pack = Path(a.pack[0])
    n_real = 2000
    with open(pack, "rb") as f:
        f.seek(32 * 500000); real = f.read(32 * n_real)
    tmp = Path(__import__("tempfile").mkdtemp()) / "slice.btd"
    tmp.write_bytes(real)
    rows = [real[i * 32:(i + 1) * 32] for i in range(n_real)]
    # exclude a handful of real keys (and one only via a FEN-derived key) to prove exclusion works
    mids = [r for r in rows if midgame_proxy(r)]
    forbidden = {key_of(r) for r in mids[:40]}
    b0, _ = board_of(mids[41])
    forbidden.add(fen_key(b0.board_fen(), "w" if b0.turn else "b"))
    excl = set(forbidden) | {mirror_key(k) for k in forbidden}
    q = 4
    s1, st1 = sample([tmp], excl, q, 3, 7, chunk_rows=256)
    s2, _ = sample([tmp], excl, q, 3, 7, chunk_rows=256)
    s3, _ = sample([tmp], excl, q, 3, 8, chunk_rows=256)
    assert s1 == s2, "not deterministic"
    assert len(s1) > 0
    keys = [key_of(rows[r["row"]]) for r in s1]
    assert not any(k in excl for k in keys), "excluded key emitted"
    assert len(set(keys)) == len(keys), "duplicate key"
    from collections import Counter
    g = Counter(r["game_index"] for r in s1)
    assert max(g.values()) <= 3, "per-game cap"
    c = Counter(r["stratum"] for r in s1)
    assert all(v <= q for v in c.values()), "quota exceeded"
    assert mirror_key(mirror_key(keys[0])) == keys[0]
    print(f"SELFTEST OK: {len(s1)} selected of {n_real}, strata {dict(c)}, max/game {max(g.values())}, seed8 differs: {s1 != s3}, stats {st1}")


if __name__ == "__main__":
    main()
