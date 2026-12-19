#!/usr/bin/env python3
"""N6 QA regression harness (builds nothing, single-threaded engines, short runs).
usage: n6_qa.py --a REF_EXE --b CAND_EXE --net NET.bnn [--only equality,options,perft,proto] [--depth 8] [--timeout 60]
  equality : default-equality of A vs B at fixed depth (1 thread, Hash 16); waits for 'bestmove' before 'quit'
  options  : every UCI option of B at min/max/default, depth-6 search on 5 FENs, legal bestmove / no crash / no hang
  perft    : startpos, kiwipete, positions 3-5 against reference node counts (engine 'perft' UCI command)
  proto    : UCI protocol sanity (isready, ucinewgame, moves, go nodes, stop, go infinite + stop)
Every engine runs in its own process behind a reader thread with hard deadlines; on timeout the process is killed,
so a bad option name/value can never hang the harness. Exit code 0 only if every row is PASS."""
import argparse, os, queue, subprocess, sys, threading, time
import chess

FENS = [  # tactical, endgame, check, mate-in-N, opening/middlegame
    chess.STARTING_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",          # kiwipete
    "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
    "rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4",
    "r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQ1RK1 w - - 0 8",
    "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",            # Qxf7# threat
    "2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1",                    # tactical
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",                                       # endgame (perft pos3)
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",                                                 # KPK
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",                                           # back-rank, Rd8#
    "8/8/8/4k3/8/8/4PK2/8 w - - 0 1",
    "8/5pk1/6p1/8/8/6P1/5PK1/3R4 w - - 0 1",                                           # rook endgame
    "4k3/8/4K3/8/8/8/8/R7 w - - 0 1",                                                  # KRK, mate in 2-ish
    "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1",                                               # mate in 1 (Ra8#)
    "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",                                                  # mate in 1
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",               # perft pos4
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",                      # perft pos5
    "4k3/8/8/8/8/8/3q4/4K3 w - - 0 1",                                                 # lone king vs queen
    "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",                  # white is in check after... (Qh4+ played) fool's mate: no legal moves handled separately
    "r1b1kbnr/pppp1ppp/2n5/4p3/2B1P2q/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",             # check on white? (Qh4 attacks)
    "4r1k1/5ppp/8/8/8/5P2/5P1P/4R1K1 b - - 0 1",                                       # check/trade
    "3k4/8/3K4/8/8/8/8/3Q4 b - - 0 1",                                                 # black k boxed
    "1k6/1pp5/1P6/8/8/8/6K1/7R b - - 0 1",
]
FENS = [f for f in FENS if chess.Board(f).legal_moves.count() > 0 and chess.Board(f).is_valid()]
CHECK_FENS = ["rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"]
SMOKE_FENS = [FENS[0], FENS[1], FENS[6], FENS[9], FENS[14]]
PERFT = [  # (name, fen, [(depth, nodes)])
    ("startpos", chess.STARTING_FEN, [(1, 20), (2, 400), (3, 8902), (4, 197281), (5, 4865609)]),
    ("kiwipete", FENS[1], [(1, 48), (2, 2039), (3, 97862), (4, 4085603)]),
    ("pos3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", [(1, 14), (2, 191), (3, 2812), (4, 43238), (5, 674624)]),
    ("pos4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", [(1, 6), (2, 264), (3, 9467), (4, 422333)]),
    ("pos5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", [(1, 44), (2, 1486), (3, 62379), (4, 2103487)]),
]


class Engine:
    """UCI engine behind a reader thread; every wait has a deadline, kill() on any timeout."""
    def __init__(self, exe, name="eng"):
        self.name = name
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.q = queue.Queue()
        self.log = []
        threading.Thread(target=self._rd, daemon=True).start()

    def _rd(self):
        for l in self.p.stdout:
            self.q.put(l.rstrip("\r\n"))
        self.q.put(None)  # EOF

    def send(self, s):
        try:
            self.p.stdin.write(s + "\n"); self.p.stdin.flush()
        except OSError:
            pass

    def wait_for(self, prefix, timeout):
        """collect lines until one starts with prefix; returns (lines, hit). hit False on timeout/EOF."""
        end = time.time() + timeout; out = []
        while True:
            try:
                l = self.q.get(timeout=max(0.01, end - time.time()))
            except queue.Empty:
                return out, False
            if l is None:
                return out, False
            out.append(l)
            if l.startswith(prefix):
                return out, True
            if time.time() > end:
                return out, False

    def alive(self):
        return self.p.poll() is None

    def kill(self):
        try: self.p.kill()
        except OSError: pass

    def close(self):
        if self.alive():
            self.send("quit")
            try: self.p.wait(timeout=3)
            except subprocess.TimeoutExpired: self.kill()
        self.kill()


def start(exe, net, hash_mb=16):
    e = Engine(exe)
    e.send("uci")
    lines, ok = e.wait_for("uciok", 20)
    if not ok: e.kill(); raise RuntimeError("no uciok")
    e.send("setoption name Threads value 1")
    e.send(f"setoption name Hash value {hash_mb}")
    if net: e.send(f"setoption name EvalFile value {net}")
    e.send("isready")
    l2, ok = e.wait_for("readyok", 60)
    if not ok: e.kill(); raise RuntimeError("no readyok")
    if net and not any("EvalFile loaded" in x for x in l2):
        raise RuntimeError("net not loaded: " + " | ".join(l2[-2:]))
    return e, lines


def search(e, fen, go, timeout, moves=""):
    e.send("ucinewgame")
    e.send("isready"); e.wait_for("readyok", 20)
    e.send(f"position fen {fen}" + (f" moves {moves}" if moves else ""))
    e.send(go)
    lines, ok = e.wait_for("bestmove", timeout)  # quit only AFTER bestmove
    if not ok: raise TimeoutError(f"no bestmove for '{go}' ({'crashed' if not e.alive() else 'hang'}) {fen}")
    best = lines[-1].split()[1]
    sc = nodes = None
    for l in lines:
        if l.startswith("info") and " score " in l and " nodes " in l:
            t = l.split(); sc = " ".join(t[t.index("score") + 1:t.index("score") + 3]); nodes = int(t[t.index("nodes") + 1])
    return best, sc, nodes


def legal(fen, mv):
    b = chess.Board(fen)
    try: return chess.Move.from_uci(mv) in b.legal_moves
    except ValueError: return False


def t_equality(a, b, net, depth, timeout, rows):
    ea = eb = None; bad = []
    try:
        ea, _ = start(a, net); eb, _ = start(b, net)
        for f in FENS:
            ra = search(ea, f, f"go depth {depth}", timeout); rb = search(eb, f, f"go depth {depth}", timeout)
            if ra != rb: bad.append(f"{f}: A={ra} B={rb}")
        rows.append((f"default-equality depth {depth} ({len(FENS)} FENs: bestmove/score/nodes)", not bad, "; ".join(bad[:3]) or f"{len(FENS)}/{len(FENS)} identical"))
    except Exception as ex:
        rows.append(("default-equality", False, repr(ex)))
    finally:
        for e in (ea, eb):
            if e: e.close()


def parse_options(lines):
    opts = []
    for l in lines:
        if not l.startswith("option name "): continue
        t = l.split(); i_t = t.index("type")
        name = " ".join(t[2:i_t]); typ = t[i_t + 1]; o = {"name": name, "type": typ}
        if "default" in t:
            i = t.index("default"); stop = [j for j, x in enumerate(t) if x in ("min", "max", "var") and j > i]
            o["default"] = " ".join(t[i + 1:(stop[0] if stop else len(t))])
        if "min" in t: o["min"] = int(t[t.index("min") + 1])
        if "max" in t: o["max"] = int(t[t.index("max") + 1])
        o["vars"] = [t[j + 1] for j, x in enumerate(t) if x == "var"]
        opts.append(o)
    return opts


SKIP_OPTS = {"EvalFile", "Ponder", "OwnBook"}  # string/irrelevant; EvalFile is fixed by --net


def t_options(exe, net, timeout, rows):
    try:
        e, hdr = start(exe, net); opts = parse_options(hdr); e.close()
    except Exception as ex:
        rows.append(("option smoke", False, repr(ex))); return
    fails = []; n = 0
    for o in opts:
        if o["name"] in SKIP_OPTS: continue
        if o["type"] == "spin":
            vals = sorted({o["min"], o["max"], int(o["default"])})
            if o["name"] == "Hash": vals = [v for v in vals if v <= 256]
            if o["name"] == "Threads": vals = [1]  # 1-thread rule while Elo runs are active
        elif o["type"] == "check": vals = ["false", "true"]
        elif o["type"] == "combo": vals = o["vars"]
        else: continue  # button
        for v in vals:
            n += 1; e = None
            try:
                e, _ = start(exe, net)
                e.send(f"setoption name {o['name']} value {v}"); e.send("isready")
                _, ok = e.wait_for("readyok", 20)
                if not ok: raise TimeoutError("no readyok after setoption")
                for f in SMOKE_FENS:
                    best, _, _ = search(e, f, "go depth 6", timeout)
                    if not legal(f, best): raise ValueError(f"illegal bestmove {best} at {f}")
            except Exception as ex:
                fails.append(f"{o['name']}={v}: {ex}")
            finally:
                if e: e.close()
    rows.append((f"option legality smoke ({len(opts)} options, {n} option/value runs x {len(SMOKE_FENS)} FENs, depth 6)", not fails,
                 "; ".join(fails[:4]) or "all legal, no crash/hang"))


def t_perft(exe, timeout, rows):
    e = None
    try:
        e, _ = start(exe, None)
        for name, fen, refs in PERFT:
            res = []
            for d, ref in refs:
                e.send(f"position fen {fen}"); e.send(f"perft {d}")
                lines, ok = e.wait_for("info string perft", timeout)
                got = int(lines[-1].split()[-1]) if ok else None
                res.append((d, ref, got))
            bad = [r for r in res if r[1] != r[2]]
            rows.append((f"perft {name} to d{refs[-1][0]}", not bad, f"mismatch (d,ref,got)={bad}" if bad else f"{refs[-1][1]} nodes ok"))
    except Exception as ex:
        rows.append(("perft", False, repr(ex)))
    finally:
        if e: e.close()


def t_proto(exe, net, timeout, rows):
    e = None; msgs = []
    def chk(name, cond, why=""):
        if not cond: msgs.append(f"{name}{(': ' + why) if why else ''}")
    try:
        e, hdr = start(exe, net)
        chk("id/uciok", any(l.startswith("id name") for l in hdr))
        e.send("isready"); chk("isready", e.wait_for("readyok", 10)[1])
        e.send("ucinewgame"); e.send("isready"); chk("ucinewgame+isready", e.wait_for("readyok", 10)[1])
        e.send("position startpos moves e2e4 e7e5 g1f3 b8c6"); e.send("go nodes 20000")
        l, ok = e.wait_for("bestmove", timeout); chk("go nodes", ok)
        if ok:
            b = chess.Board(); [b.push_uci(m) for m in "e2e4 e7e5 g1f3 b8c6".split()]
            chk("go nodes legal", chess.Move.from_uci(l[-1].split()[1]) in b.legal_moves, l[-1])
            nn = [int(x.split()[x.split().index("nodes") + 1]) for x in l if " nodes " in x and x.startswith("info")]
            chk("go nodes budget", bool(nn) and nn[-1] < 20000 * 3, str(nn[-1:]))
        e.send("position startpos"); e.send("go depth 30"); time.sleep(0.2); e.send("stop")
        l, ok = e.wait_for("bestmove", 10); chk("go+stop answers bestmove", ok)
        e.send("go infinite")
        l, early = e.wait_for("bestmove", 0.5); chk("infinite must not stop by itself", not early)
        e.send("stop"); l, ok = e.wait_for("bestmove", 10); chk("infinite+stop answers bestmove", ok)
        e.send("position fen " + FENS[1]); e.send("go movetime 200")
        l, ok = e.wait_for("bestmove", 5); chk("go movetime", ok)
        e.send("go wtime 2000 btime 2000 winc 0 binc 0"); l, ok = e.wait_for("bestmove", 10); chk("go wtime/btime", ok)
        e.send("garbage command"); e.send("isready"); chk("survives unknown command", e.wait_for("readyok", 10)[1])
        e.send("quit")
        try: e.p.wait(timeout=5); chk("quit exits", True)
        except subprocess.TimeoutExpired: chk("quit exits", False)
    except Exception as ex:
        msgs.append(repr(ex))
    finally:
        if e: e.close()
    rows.append(("UCI protocol sanity", not msgs, "; ".join(msgs) or "isready/ucinewgame/moves/go nodes/stop/infinite+stop ok"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True); ap.add_argument("--b", required=True); ap.add_argument("--net", required=True)
    ap.add_argument("--only", default="equality,options,perft,proto"); ap.add_argument("--depth", type=int, default=8)
    ap.add_argument("--timeout", type=float, default=60)
    a = ap.parse_args(); only = set(a.only.split(",")); rows = []
    for x in (a.a, a.b, a.net):
        if not os.path.exists(x): sys.exit(f"missing: {x}")
    if "equality" in only: t_equality(a.a, a.b, a.net, a.depth, a.timeout, rows)
    if "options" in only: t_options(a.b, a.net, a.timeout, rows)
    if "perft" in only: t_perft(a.b, a.timeout, rows)
    if "proto" in only: t_proto(a.b, a.net, a.timeout, rows)
    print(f"{'RESULT':<7} {'CHECK':<95} DETAIL")
    for n, ok, d in rows: print(f"{'PASS' if ok else 'FAIL':<7} {n:<95} {d}")
    allok = all(r[1] for r in rows); print("OVERALL", "PASS" if allok else "FAIL"); sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
