#!/usr/bin/env python3
"""Fetch and verify the complete 3-4-5 piece Syzygy set (WDL .rtbw + DTZ .rtbz) from the public Lichess mirror (free, TLS-verified).

Verification (no hash list is published by the mirror, so the evidence is layered and recorded in MANIFEST.json):
  1. completeness: the 145 expected material signatures (3/4/5 men, both sides) exist for WDL and for DTZ - computed locally, not read from the server;
  2. transfer: byte count == server Content-Length for every file; files are written to .part and renamed only when complete (resumable);
  3. format: python-chess opens every table (magic number, piece-count and DTZ/WDL pairing checks);
  4. content: `verify` probes positions (from stored games plus random legal endings) with the local WDL and DTZ files, checks WDL/DTZ consistency
     and compares a sample against the Lichess tablebase API (the fixture of research/vidbot-tablebase-evidence is included).
sha256 of every file is stored so a later copy can be compared. Tablebases are used for play and for post-game analysis only, never as training labels.
usage: n5_syzygy_fetch.py fetch DEST | verify DEST [--api-sample N]"""
import hashlib, itertools, json, sys, time, urllib.request, random
from pathlib import Path
BASE = "https://tablebase.lichess.ovh/tables/standard/"
SETS = (("3-4-5-wdl", ".rtbw"), ("3-4-5-dtz", ".rtbz"))
PIECES = "QRBNP"


def signatures():
    """All 3-, 4- and 5-man material signatures as the Syzygy file naming (strong side first, e.g. KQvK, KRPvKN), computed locally."""
    out = set()
    def side(n):  # all multisets of n non-king pieces ordered Q R B N P
        return ["".join(c) for c in itertools.combinations_with_replacement(PIECES, n)]
    for total in (3, 4, 5):
        for a in range(0, total - 1):
            b = total - 2 - a  # non-king pieces for strong / weak side
            for sa in side(a):
                for sb in side(b):
                    w, bl = "K" + sa, "K" + sb
                    key = lambda s: (len(s), tuple(5 - PIECES.index(c) for c in s[1:]))  # more pieces first, then Q>R>B>N>P
                    if key(w) >= key(bl): out.add(f"{w}v{bl}")
    return sorted(out)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def fetch(dest):
    dest = Path(dest); dest.mkdir(parents=True, exist_ok=True)
    sigs = signatures()
    print(len(sigs), "signatures", flush=True)
    for folder, ext in SETS:
        listing = urllib.request.urlopen(BASE + folder + "/", timeout=60).read().decode()
        remote = {s for s in sigs if f'href="{s}{ext}"' in listing}
        missing = [s for s in sigs if s not in remote]
        print(folder, "remote", len(remote), "missing on server", missing[:10], flush=True)
        for s in sorted(remote):
            f = dest / (s + ext)
            req = urllib.request.Request(BASE + folder + "/" + s + ext)
            with urllib.request.urlopen(req, timeout=120) as r:
                n = int(r.headers["Content-Length"])
                if f.exists() and f.stat().st_size == n: continue
                part = f.with_suffix(ext + ".part")
                with open(part, "wb") as o:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        o.write(b)
                if part.stat().st_size != n: raise RuntimeError(f"short transfer {s}{ext}: {part.stat().st_size} != {n}")
                part.replace(f)
        print(folder, "done", flush=True)


def verify(dest, api_sample=0):
    import chess, chess.syzygy
    dest = Path(dest); sigs = signatures(); rep = {"files": {}, "missing": [], "errors": []}
    for s in sigs:
        for ext in (".rtbw", ".rtbz"):
            f = dest / (s + ext)
            if not f.exists(): rep["missing"].append(s + ext)
            else: rep["files"][s + ext] = {"bytes": f.stat().st_size, "sha256": sha(f)}
    rep["expected"] = 2 * len(sigs)
    tb = chess.syzygy.open_tablebase(str(dest))
    rng = random.Random(7); probed = 0; incons = 0; wdl_hist = {}
    for _ in range(4000):
        b = chess.Board(None)
        n = rng.choice([3, 4, 5]); sig = rng.choice([s for s in sigs if len(s.replace("v", "")) == n])
        w, bl = sig.split("v"); sqs = rng.sample(range(64), n)
        pcs = [(c, chess.WHITE) for c in w] + [(c, chess.BLACK) for c in bl]
        for (c, col), sq in zip(pcs, sqs):
            if c == "P" and chess.square_rank(sq) in (0, 7): sq = rng.choice([x for x in range(8, 56) if x not in sqs])
            b.set_piece_at(sq, chess.Piece(chess.PIECE_SYMBOLS.index(c.lower()), col))
        b.turn = rng.choice([chess.WHITE, chess.BLACK])
        if not b.is_valid() or b.is_check() and False: continue
        try:
            wdl = tb.probe_wdl(b); dtz = tb.probe_dtz(b)
        except Exception as e:
            rep["errors"].append(f"{b.fen()}: {e}"); continue
        probed += 1; wdl_hist[wdl] = wdl_hist.get(wdl, 0) + 1
        if (wdl > 0) != (dtz > 0) and not (wdl == 0 and dtz == 0) and not (abs(wdl) == 1 and dtz != 0 and (wdl > 0) == (dtz > 0)):
            incons += 1
    rep.update({"probed": probed, "wdl_dtz_inconsistent": incons, "wdl_histogram": wdl_hist})
    # fixture from research/vidbot-tablebase-evidence (objective draws) + optional API sample
    fx = Path(__file__).resolve().parents[1] / "tests/fixtures/vidbot_tablebase_wdl.json"
    api_bad = []
    if fx.exists():
        for c in json.loads(fx.read_text())["cases"]:
            b = chess.Board(c["fen"])
            if chess.popcount(b.occupied) > 5: rep.setdefault("fixture_skipped_over_5_men", []).append(c["fen"]); continue  # only the HTTP API covers these
            keep = []
            for m in b.legal_moves:
                b.push(m)
                try: w = -tb.probe_wdl(b)
                except Exception: w = None
                b.pop()
                if w == 0: keep.append(m.uci())
            if set(keep) != set(c["wdl_preserving_moves"]): api_bad.append({"fen": c["fen"], "local": sorted(keep), "fixture": sorted(c["wdl_preserving_moves"])})
        rep["fixture_cases"] = len(json.loads(fx.read_text())["cases"]) - len(rep.get("fixture_skipped_over_5_men", [])); rep["fixture_disagreements"] = api_bad
    if api_sample:  # independent cross-check against the public Lichess tablebase service (synthetic random positions only, no personal data)
        import urllib.parse
        cats = {"win": 2, "cursed-win": 1, "draw": 0, "blessed-loss": -1, "loss": -2}; bad = []; asked = 0
        for _ in range(api_sample * 3):
            if asked >= api_sample: break
            b = chess.Board(None); sig = rng.choice([s for s in sigs if len(s.replace("v", "")) in (4, 5)]); w, bl = sig.split("v"); n = len(w) + len(bl)
            sqs = rng.sample(range(64), n)
            for (c, col), sq in zip([(c, chess.WHITE) for c in w] + [(c, chess.BLACK) for c in bl], sqs):
                if c == "P" and chess.square_rank(sq) in (0, 7): sq = rng.choice([x for x in range(8, 56) if x not in sqs])
                b.set_piece_at(sq, chess.Piece(chess.PIECE_SYMBOLS.index(c.lower()), col))
            b.turn = rng.choice([chess.WHITE, chess.BLACK])
            if not b.is_valid(): continue
            try: loc = tb.probe_wdl(b)
            except Exception: continue
            r = json.loads(urllib.request.urlopen("https://tablebase.lichess.ovh/standard?fen=" + urllib.parse.quote(b.fen()), timeout=30).read())
            asked += 1; time.sleep(0.4)
            if cats[r["category"]] != loc: bad.append({"fen": b.fen(), "local": loc, "api": r["category"]})
        rep["api_sample"] = asked; rep["api_disagreements"] = bad
    rep["ok"] = not rep["missing"] and not rep.get("api_disagreements") and not rep["errors"] and incons == 0 and not api_bad
    (dest / "MANIFEST.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "files"}, indent=1)[:2500])
    return rep["ok"]


if __name__ == "__main__":
    if sys.argv[1] == "fetch": fetch(sys.argv[2])
    else: sys.exit(0 if verify(sys.argv[2], int(sys.argv[sys.argv.index("--api-sample") + 1]) if "--api-sample" in sys.argv else 0) else 1)
